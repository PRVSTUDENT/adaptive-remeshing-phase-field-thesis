# -*- coding: utf-8 -*-
"""Conditional localized donor-preserving wake-refinement mesh candidate
(step 8 of C07_OPERATIVE_DAMAGE_TRANSFER_AND_CERTIFIED_PROJECTION_CLOSURE_V5).

Offline only.  Uses the same generalized transfer/projection/certification core
as the fixed-mesh V5 study.  No deck execution, no PBS, no source modification.
"""

import gzip
import json
import os
import sys
import time
from collections import OrderedDict

import numpy as np
from scipy import sparse

HERE = os.path.dirname(os.path.abspath(__file__))
V5DIR = os.path.normpath(os.path.join(HERE, ".."))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", ".."))
V3DIR = os.path.join(REPO, "results", "validation", "case3_orchestration", "agent1_c07")
V3VER = os.path.join(V3DIR, "verification")
sys.path.insert(0, V3VER)
sys.path.insert(0, HERE)
import c07_current_transfer_and_hold_audit as prev
import c07_v5_transfer_core as core
import c07_v5_operative_and_closure as mainmod

PREP = os.path.join(REPO, "models", "pandey_kumar_mode1", "325_c22_restart_investigation", "prospective_prep")
DECK_C07 = os.path.join(PREP, "PK_METHOD_C_CASE3_CYCLE7.inp")
DECK_C06 = os.path.join(PREP, "PK_METHOD_C_CASE3_CYCLE6.inp")
DONOR_STATE = os.environ.get("C07_DONOR_STATE", os.path.join(
    mainmod.SCRATCH, "C06_terminal_state.json"))
TOL = core.TOL
L0_VAL = 0.2850
GC_VAL = 0.002280
MAX_REFINE_ELEMENTS = 180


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
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, indent=2, default=_conv)
        fh.write("\n")
    return sha256(path)


def rp(path):
    try:
        return os.path.relpath(path, REPO).replace("\\", "/")
    except Exception:
        return path


def main():
    t0 = time.time()
    def say(m):
        print(m, flush=True)

    ctx = json.load(open(os.path.join(V5DIR, "C07_V5_STAGE_CONTEXT.json")))
    cert = json.load(open(os.path.join(V5DIR, "C07_V5_CONTINUUM_CERTIFICATION.json")))
    reconc = json.load(open(os.path.join(V5DIR, "C07_V5_TRANSFER_EVIDENCE_RECONCILIATION.json")))
    prov = reconc["provenance"]

    # condition check
    unresolved_area = float(ctx["unresolved_area_mm2"])
    fail_area = float(ctx["certified_fail_area_mm2"])
    fixed_mesh_certified = bool(cert["candidate_physical_acceptance"])
    distortion_unacceptable = bool(float(ctx["final_max_nodal_inflation"]) > 0.05)
    prepare_condition = (not fixed_mesh_certified) or distortion_unacceptable

    # load meshes/donor/final field
    donor = json.load(open(DONOR_STATE, "r"))
    donor_d = {int(k): float(v) for k, v in donor["d_nodal"].items()}
    donor_mesh = prev.parse_layered_deck_mesh(DECK_C06)
    r_mesh = prev.parse_layered_deck_mesh(DECK_C07)
    rnodes = sorted(r_mesh["nodes"].keys())
    ridx = {n: i for i, n in enumerate(rnodes)}
    X = np.array([r_mesh["nodes"][n][0] for n in rnodes])
    Y = np.array([r_mesh["nodes"][n][1] for n in rnodes])
    d_final = np.zeros(len(rnodes))
    fcsv = os.path.join(V5DIR, "C07_V5_ROUND3_CONSTRAINED_NODAL_DAMAGE.csv.gz")
    with gzip.open(fcsv, "rt", encoding="utf-8") as fh:
        fh.readline()
        for line in fh:
            p = line.strip().split(",")
            d_final[ridx[int(p[0])]] = float(p[5])
    df_don = core.FEField(donor_mesh, donor_d, bin_size=1.0)

    # candidate selection: donor-observed damage > 0.5 and audited V4 refine defect locations
    dv_nodes, ins_nodes = df_don.eval_values(X, Y)
    assert ins_nodes.all()
    defect_counts = {}
    refine_csv = os.path.join(V5DIR, "C07_V5_V4_21X21_REFINE_VIOLATIONS.csv.gz")
    refine_pts = []
    if os.path.isfile(refine_csv):
        with gzip.open(refine_csv, "rt", encoding="utf-8") as fh:
            fh.readline()
            for line in fh:
                p = line.strip().split(",")
                refine_pts.append((float(p[0]), float(p[1])))
    rfield = core.FEField(r_mesh, {n: 0.0 for n in rnodes}, bin_size=1.0)
    if refine_pts:
        rp_arr = np.array(refine_pts)
        eid, W, ins = rfield.eval_points(rp_arr[:, 0], rp_arr[:, 1])
        for k in np.where(ins)[0]:
            e = int(eid[k])
            if e < rfield.nq:
                geid = ("q", int(rfield.qids[e]))
            else:
                geid = ("t", int(rfield.tids[e - rfield.nq]))
            defect_counts[geid] = defect_counts.get(geid, 0) + 1
    quads = r_mesh["quads"]
    tris = r_mesh["tris"]
    cand = []
    for eid, conn in quads.items():
        dmax = float(max(dv_nodes[ridx[n]] for n in conn))
        cnt = defect_counts.get(("q", int(eid)), 0)
        if cnt > 0 or dmax > 0.5:
            cand.append((0 if cnt > 0 else 1, -cnt, -dmax, "q", int(eid), dmax, cnt))
    for eid, conn in tris.items():
        dmax = float(max(dv_nodes[ridx[n]] for n in conn))
        cnt = defect_counts.get(("t", int(eid)), 0)
        if cnt > 0 or dmax > 0.5:
            cand.append((0 if cnt > 0 else 1, -cnt, -dmax, "t", int(eid), dmax, cnt))
    cand.sort()
    selected = cand[:MAX_REFINE_ELEMENTS]
    sel_q = set(e for typ, e in [(c[3], c[4]) for c in selected] if typ == "q")
    sel_t = set(e for typ, e in [(c[3], c[4]) for c in selected] if typ == "t")
    say("[step8] candidates total=%d selected q=%d t=%d (cap %d)"
        % (len(cand), len(sel_q), len(sel_t), MAX_REFINE_ELEMENTS))

    cand_mesh = mainmod.build_refined_mesh(r_mesh, sel_q, sel_t)
    q_orig = mainmod.mesh_quality_metrics(r_mesh)
    q_cand = mainmod.mesh_quality_metrics(cand_mesh)
    say("[step8] refined mesh: nodes %d -> %d, elements %d -> %d, area %.6f -> %.6f"
        % (q_orig["n_nodes"], q_cand["n_nodes"], q_orig["total_elements"], q_cand["total_elements"],
           q_orig["area_total_mm2"], q_cand["area_total_mm2"]))

    # write mesh candidate JSON and physical INP
    mesh_json_obj = OrderedDict([
        ("record", "C07_V5_LOCAL_WAKE_REFINEMENT_MESH_CANDIDATE"),
        ("status", "PREPARED_ONLY_OFFLINE_MESH_CANDIDATE__NO_DECK__NO_DATACHECK__NO_SOLVE"),
        ("selection_rule",
         "receiver elements containing audited V4 21x21 refine violation coordinates OR with donor-observed "
         "FE nodal damage > 0.5; capped at %d elements sorted by defect count then donor max damage; "
         "no future-path seeding and no uniform refinement" % MAX_REFINE_ELEMENTS),
        ("selection", {"candidates_total": len(cand), "selected_total": len(selected),
                       "selected_quads": len(sel_q), "selected_tris": len(sel_t),
                       "selected_element_area_mm2": float(sum_core_area(r_mesh, sel_q, sel_t))}),
        ("nodes", [[int(n), float(xy[0]), float(xy[1])] for n, xy in sorted(cand_mesh["nodes"].items())]),
        ("quads", [[int(e), [int(x) for x in c]] for e, c in sorted(cand_mesh["quads"].items())]),
        ("tris", [[int(e), [int(x) for x in c]] for e, c in sorted(cand_mesh["tris"].items())]),
    ])
    mesh_json_path = os.path.join(V5DIR, "C07_V5_LOCAL_WAKE_REFINEMENT_MESH_CANDIDATE.json")
    mesh_json_sha = dump_json(mesh_json_path, mesh_json_obj)
    inp_path = os.path.join(V5DIR, "C07_V5_LOCAL_WAKE_REFINEMENT_MESH_CANDIDATE_PHYS.inp")
    with open(inp_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("** C07 V5 localized donor-preserving wake-refinement PHYS mesh candidate (offline only)\n")
        fh.write("*NODE\n")
        for n, xy in sorted(cand_mesh["nodes"].items()):
            fh.write("%d, %.10g, %.10g\n" % (n, xy[0], xy[1]))
        fh.write("*ELEMENT, TYPE=CPE4, ELSET=PHYS_QUAD\n")
        for e, c in sorted(cand_mesh["quads"].items()):
            fh.write("%d, %s\n" % (e, ", ".join(str(x) for x in c)))
        fh.write("*ELEMENT, TYPE=CPE3, ELSET=PHYS_TRI\n")
        for e, c in sorted(cand_mesh["tris"].items()):
            fh.write("%d, %s\n" % (e, ", ".join(str(x) for x in c)))
    inp_sha = sha256(inp_path)
    say("[step8] wrote mesh candidate JSON sha %s INP sha %s" % (mesh_json_sha[:16], inp_sha[:16]))

    # generalized transfer and audits on candidate mesh
    cand_nodes = sorted(cand_mesh["nodes"].keys())
    cidx = {n: i for i, n in enumerate(cand_nodes)}
    cd0_dict = core.transfer_nodal_generalized(donor_mesh, donor_d, cand_mesh)
    cd0 = np.array([cd0_dict[n] for n in cand_nodes], dtype=float)
    say("[step8] building candidate canonical sets")
    csets, _ = core.build_canonical_sets(cand_mesh, df_don, baseline_d=cd0)
    SET_KEYS = ["M1_donor_phase_nodes", "M2_receiver_phase_nodes", "M3_receiver_quad_gauss_points",
                "M4_receiver_tri_integration_points", "M5_wake_interior_quad_samples",
                "M6_wake_interior_tri_samples", "M7_receiver_element_centroids"]
    base_aud = OrderedDict((k, core.audit_set(csets[k], cd0, name=k)) for k in SET_KEYS)
    cnids, cnid_to_i, cX, cY, cqids, ctids, cqconn, ctconn = core.mesh_arrays(cand_mesh)
    cqa, cta, carea, ctotal = core.nodal_area_weights(cX, cY, cqconn, ctconn)
    say("[step8] candidate baseline canonical min: %s"
        % {k: base_aud[k]["min_delta"] for k in SET_KEYS})
    A_base, b_base = core.build_constraint_system(csets, [], n_nodes=len(cnids))
    ccases = core.build_intersection_cases(cand_mesh, donor_mesh, donor_d, bin_size=1.0, verbose=True)
    cdelta0 = core.pair_sample_delta(ccases, cd0, df_don.d)
    keys = set(); eC = []; eW = []; eb = []
    for i in np.where(cdelta0 < 0.0)[0]:
        px, py = ccases["sample_xy"][i]
        key = (round(float(px), 9), round(float(py), 9))
        if key in keys:
            continue
        keys.add(key)
        eC.append(ccases["sample_Crec"][i]); eW.append(ccases["sample_Wrec"][i])
        eb.append(float(np.sum(ccases["sample_Wdon"][i] * df_don.d[ccases["sample_Cdon"][i]])))
    if eC:
        A = sparse.vstack([A_base, core.sparse_rows_from_CW(np.array(eC, dtype=np.int64),
                                                           np.array(eW), len(cnids))]).tocsc()
        b = np.concatenate([b_base, np.array(eb)])
    else:
        A, b = A_base, b_base
    d_c, res_lp = core.solve_linf(A, b, cd0)
    say("[step8] candidate LP status %s rows=%d" % (res_lp.message, A.shape[0]))
    E0c = core.fracture_energy(cX, cY, cqconn, ctconn, cd0, L0_VAL, GC_VAL)
    Eproj = core.fracture_energy(cX, cY, cqconn, ctconn, d_c, L0_VAL, GC_VAL) if d_c is not None else None
    metrics = core.model_metrics(d_c, cd0, carea, cX, cY, cqconn, ctconn, E0=E0c[0],
                                 l0=L0_VAL, gc=GC_VAL) if d_c is not None else None
    final_aud = OrderedDict((k, core.audit_set(csets[k], d_c, name=k)) for k in SET_KEYS) if d_c is not None else {}
    final_pair = core.pair_sample_delta(ccases, d_c, df_don.d) if d_c is not None else None
    cert_cand = None
    if d_c is not None:
        cls_c, ms_c, lb_c, cert_cand = core.classify_pairs(ccases, d_c, df_don.d)
    # representation analysis
    orig_base = reconc["baseline_canonical_audit"]
    repr_analysis = OrderedDict()
    repr_analysis["baseline_M1_to_M7_min_delta_original_mesh"] = {
        k: orig_base[k]["min_delta"] for k in SET_KEYS}
    repr_analysis["baseline_M1_to_M7_min_delta_candidate_mesh"] = {
        k: base_aud[k]["min_delta"] for k in SET_KEYS}
    repr_analysis["baseline_violations_original_mesh_total"] = int(sum(orig_base[k]["violations"] for k in SET_KEYS))
    repr_analysis["baseline_violations_candidate_mesh_total"] = int(sum(base_aud[k]["violations"] for k in SET_KEYS))
    repr_analysis["mesh_overhead"] = {
        "node_overhead": q_cand["n_nodes"] - q_orig["n_nodes"],
        "element_overhead": q_cand["total_elements"] - q_orig["total_elements"],
        "node_overhead_pct": 100.0 * (q_cand["n_nodes"] - q_orig["n_nodes"]) / q_orig["n_nodes"],
        "element_overhead_pct": 100.0 * (q_cand["total_elements"] - q_orig["total_elements"]) / q_orig["total_elements"],
    }
    out = OrderedDict()
    out["record"] = "C07_V5_CONDITIONAL_DONOR_PRESERVING_MESH_CANDIDATE_AUDIT"
    out["operation_id"] = "C07_OPERATIVE_DAMAGE_TRANSFER_AND_CERTIFIED_PROJECTION_CLOSURE_V5"
    out["executor_agent"] = "AGENT_1"
    out["pbs_this_operation"] = 0
    out["provenance"] = prov
    out["condition"] = {
        "fixed_mesh_certified": fixed_mesh_certified,
        "unresolved_area_mm2": unresolved_area,
        "certified_fail_area_mm2": fail_area,
        "distortion_unacceptable_by_internal_screen": distortion_unacceptable,
        "prepare_candidate": prepare_condition,
        "decision": "PREPARED_ONE_OFFLINE_MESH_CANDIDATE" if prepare_condition else "NOT_REQUIRED",
    }
    out["selection"] = {"candidates_total": len(cand), "selected_total": len(selected),
                        "selected_quads": len(sel_q), "selected_tris": len(sel_t),
                        "selected_quads_list": sorted(sel_q)[:50], "selected_tris_list": sorted(sel_t)[:50],
                        "selection_rule": mesh_json_obj["selection_rule"]}
    out["mesh_quality"] = {"original": q_orig, "candidate": q_cand,
                           "area_conservation_error_mm2": float(q_cand["area_total_mm2"] - q_orig["area_total_mm2"])}
    out["mesh_candidate_files"] = {
        "json": {"path": rp(mesh_json_path), "sha256": mesh_json_sha},
        "phys_inp": {"path": rp(inp_path), "sha256": inp_sha},
    }
    out["field_representation_analysis"] = repr_analysis
    out["candidate_transfer_and_projection"] = {
        "canonical_baseline_audit": base_aud,
        "canonical_final_audit": final_aud,
        "baseline_pair_level1_min_delta": float(cdelta0.min()),
        "baseline_pair_level1_violations": int((cdelta0 < -TOL).sum()),
        "final_pair_level1_min_delta": (float(final_pair.min()) if final_pair is not None else None),
        "final_pair_level1_violations": (int((final_pair < -TOL).sum()) if final_pair is not None else None),
        "constraint_rows": int(A.shape[0]),
        "solver_status": int(res_lp.status), "solver_message": res_lp.message,
        "metrics": metrics,
        "E_f_receiver_baseline_on_candidate_mesh": float(E0c[0]),
        "E_f_projected_on_candidate_mesh": float(Eproj[0]) if Eproj is not None else None,
        "certification_summary": cert_cand,
        "runtime_s": float(time.time() - t0),
    }
    out["status"] = "PREPARED_ONLY_OFFLINE_MESH_CANDIDATE__NO_DECK__NO_DATACHECK__NO_SOLVE"
    out["note"] = ("This is the single optional offline donor-preserving localized wake-refinement mesh candidate "
                   "authorised by the V5 operation bound.  No full layered deck, datacheck, solve or deployment "
                   "was produced.  The fixed-mesh V4/V5 field remains the primary offline comparison.")
    out_path = os.path.join(V5DIR, "C07_V5_CONDITIONAL_DONOR_PRESERVING_MESH_CANDIDATE.json")
    out_sha = dump_json(out_path, out)
    print("STEP8_DONE mesh_json_sha=%s out_sha=%s runtime=%.1fs" % (mesh_json_sha, out_sha, time.time() - t0), flush=True)
    return 0


def sum_core_area(mesh, sel_q, sel_t):
    nodes = mesh["nodes"]
    tot = 0.0
    for e in sel_q:
        tot += abs(core.polygon_area(np.array([nodes[n] for n in mesh["quads"][e]])))
    for e in sel_t:
        tot += abs(core.polygon_area(np.array([nodes[n] for n in mesh["tris"][e]])))
    return float(tot)


if __name__ == "__main__":
    sys.exit(main())
