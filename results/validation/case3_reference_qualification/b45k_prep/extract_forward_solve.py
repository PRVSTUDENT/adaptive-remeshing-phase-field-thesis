"""Extract B45K forward-solve observables (offline; requires a completed solve ODB/dat -- prepared, not run).

Correction A4_B45K_HARVEST_EXTRACT_CORRECTION_V1 (offline code correction; 0 PBS; no resubmission of
B45K 1428728). Registered severance criteria are PRESERVED, not relaxed: RF2 < 5 % of peak with
both-ligament connectivity broken; chronological accepted-increment order; LPF/u2 may be
nonmonotonic (REF-CORR-07).

UEL provenance (declared, not hidden)
------------------------------------
UEL_SHA_HISTORICAL_REF_B = "E5C98B6F"  -- historical UEL executed by the ORIGINAL REF-B job 1424426
                                        (f42_native_miseseri_interface_v1.for; PBS EXPECTED_UEL_SHA).
UEL_SHA_CURRENT         = "CE8D5EDC"  -- current frozen production UEL bound by the B45K candidate
                                        (f42_mixed_uel.for, full hash in UEL_SHA_CURRENT_FULL).
The substitution is a declared confound: the Step-1 parity gate (RF2 at u2 = 0.05 within 1 % of
~3.90 kN) must pass before any B45K-vs-REF-B comparison is trusted.
"""
from __future__ import annotations

import json
import os

UEL_SHA_HISTORICAL_REF_B = "E5C98B6F"
UEL_SHA_CURRENT = "CE8D5EDC"
UEL_SHA_CURRENT_FULL = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
UEL_SUBSTITUTION_DECLARED = True

# SVARS / SDV layout of f42_mixed_uel.for (header ABI):
#   phase elements (JTYPE 1,3): SVARS(1..4)=d per GP, SVARS(13)=d_avg, SVARS(15)=g(d)
#   mechanical elements (JTYPE 2,4): SVARS(9..10)=d,g(d); SVARS(14..15)=d,g(d)
# Field output for umatelem requests MISESERI, MISESAVG, S, E, SDV in both steps.
PHASE_DAMAGE_SDV_INDEX = 14   # 1-based SDV carrying phase-field damage d (STATEV(14) = d)
DAMAGE_THRESHOLD = 0.9        # damage above this removes the element from the ligament graph

# Registered severance criterion (unchanged): RF2 < 5 % of peak with both-ligament connectivity broken.
SEVERANCE_FORCE_FRACTION = 0.05


def _sign(x, tol=0.0):
    return 0 if abs(x) <= tol else (1 if x > 0 else -1)


# --------------------------------------------------------------------------- severance classification
def classify(rfu_rows, peak_rf2, connectivity=None):
    """rfu_rows: chronological [(step, inc, lpf, u2, rf2, max_damage)] accepted increments only.

    connectivity: optional dict from extract_crack_connectivity(...) carrying
    "both_ligaments_broken". Force-only severance is necessary, NOT sufficient.
    """
    if not rfu_rows:
        raise ValueError("classify requires at least one accepted increment")
    term = rfu_rows[-1]
    severed_by_force = term[4] < SEVERANCE_FORCE_FRACTION * peak_rf2
    connectivity_broken = connectivity.get("both_ligaments_broken") if isinstance(connectivity, dict) else None
    result = {"peak_rf2_kn": peak_rf2, "terminal": term, "severed_by_force": severed_by_force,
              "connectivity_broken": connectivity_broken, "n_accepted": len(rfu_rows)}
    if connectivity_broken is None:
        result["severed"] = None
        result["note"] = ("Connectivity NOT confirmed from SDV fields: force-only is necessary, "
                          "not sufficient. Pass connectivity=extract_crack_connectivity(...).")
    else:
        result["severed"] = bool(severed_by_force and connectivity_broken)
    return result


# --------------------------------------------------------------------------- RIKS ordering
def detect_turning_points(rows):
    """Detect RIKS turning points: a repeated u2 while LPF keeps changing (REF-CORR-07).

    RIKS rows are ordered by ACCEPTED INCREMENT, not by u2: the arc-length path may reverse u2
    while LPF continues. Re-sorting by u2 would silently merge the loading and unloading branches.
    Returns one record per repeated-u2 run, including whether the u2 direction actually flipped.
    """
    if not rows:
        return []
    runs = []  # (first row index, u2) of each distinct-u2 run
    for idx, row in enumerate(rows):
        if not runs or row[3] != runs[-1][1]:
            runs.append((idx, row[3]))
    turns = []
    for k, (start, u2) in enumerate(runs):
        end = runs[k + 1][0] if k + 1 < len(runs) else len(rows)
        repeats = [(j, rows[j][2]) for j in range(start + 1, end)
                   if rows[j][3] == u2 and rows[j][2] != rows[j - 1][2]]
        if not repeats:
            continue
        d_in = _sign(u2 - runs[k - 1][1]) if k > 0 else 0
        d_out = _sign(runs[k + 1][1] - u2) if k + 1 < len(runs) else 0
        turns.append({"first_index": start, "last_index": end - 1, "u2_mm": u2,
                      "lpf_first": rows[start][2], "lpf_last": rows[end - 1][2],
                      "repeated_u2_with_changing_lpf": len(repeats),
                      "direction_in": d_in, "direction_out": d_out,
                      "direction_change": d_in != 0 and d_out != 0 and d_in != d_out})
    return turns


def split_branches(rows):
    """Split a chronological path at u2 direction reversals; branches are never merged."""
    if not rows:
        return []
    branches = [[rows[0]]]
    prev_dir = 0
    for r in rows[1:]:
        d = _sign(r[3] - branches[-1][-1][3])
        if d != 0 and prev_dir != 0 and d != prev_dir:
            branches.append([r])
        else:
            branches[-1].append(r)
        if d != 0:
            prev_dir = d
    return branches


def _branch_series(seg):
    """Monotone (u2, rf2, lpf) series of one branch; duplicate u2 collapsed to first occurrence."""
    xs, ys, lp = [], [], []
    for r in seg:
        if xs and r[3] == xs[-1]:
            continue
        xs.append(r[3])
        ys.append(r[4])
        lp.append(r[2])
    if len(xs) > 1 and xs[0] > xs[-1]:  # descending branch -> reverse for interpolation
        xs, ys, lp = xs[::-1], ys[::-1], lp[::-1]
    return xs, ys, lp


def matched_compare(ref_rows, mc_envelope_rows, grid):
    """Linear-interp both curves at a matched u2 grid in CHRONOLOGICAL RIKS order.

    The path is split into monotone u2 branches (split_branches); each branch is interpolated
    separately and reported with its branch index and LPF range. A grid point covered by more
    than one branch is reported as AMBIGUOUS (all candidates listed, value None) -- branches are
    never averaged or merged.
    """
    import numpy as np

    def prepared(rows):
        out = []
        for bi, seg in enumerate(split_branches(rows)):
            xs, ys, lp = _branch_series(seg)
            out.append({"branch": bi, "u2": xs, "rf2": ys, "lpf": lp,
                        "step_inc": [(r[0], r[1]) for r in seg]})
        return out

    ref_b, mc_b = prepared(ref_rows), prepared(mc_envelope_rows)
    out = []
    for u in grid:
        rec = {"u2_mm": u}
        for key, branches in (("RF2_B45K_RIKS_kN", ref_b), ("RF2_MethodC_envelope_kN", mc_b)):
            hits = []
            for br in branches:
                xs = br["u2"]
                if not xs:
                    continue
                if len(xs) == 1:
                    if xs[0] == u:
                        hits.append({"branch": br["branch"], "value": float(br["rf2"][0]),
                                     "lpf": br["lpf"][0]})
                    continue
                if u < xs[0] or u > xs[-1]:
                    continue
                hits.append({"branch": br["branch"], "value": float(np.interp(u, xs, br["rf2"])),
                             "lpf_range": [min(br["lpf"]), max(br["lpf"])]})
            rec[key] = hits[0]["value"] if len(hits) == 1 else None
            rec[key + "_branch"] = hits[0]["branch"] if len(hits) == 1 else None
            rec[key + "_n_branch_hits"] = len(hits)
            if len(hits) > 1:
                rec[key + "_ambiguous_branches"] = hits
        a, b = rec["RF2_B45K_RIKS_kN"], rec["RF2_MethodC_envelope_kN"]
        rec["pct_diff_B45K_vs_MC"] = None if (a is None or not b) else 100 * (a - b) / b
        out.append(rec)
    return out


# --------------------------------------------------------------------------- SDV crack connectivity
def _edge_adjacency(conn_by_element):
    edges = {}
    for eid, conn in conn_by_element.items():
        n = len(conn)
        for i in range(n):
            a, b = conn[i], conn[(i + 1) % n]
            edges.setdefault((min(a, b), max(a, b)), []).append(eid)
    adjacency = {}
    for elems in edges.values():
        for i, a in enumerate(elems):
            for b in elems[i + 1:]:
                adjacency.setdefault(a, set()).add(b)
                adjacency.setdefault(b, set()).add(a)
    return adjacency


def _components(active, adjacency):
    seen, comps = set(), []
    for start in sorted(active):
        if start in seen:
            continue
        stack, comp = [start], []
        seen.add(start)
        while stack:
            e = stack.pop()
            comp.append(e)
            for nb in sorted(adjacency.get(e, ())):
                if nb in active and nb not in seen:
                    seen.add(nb)
                    stack.append(nb)
        comps.append(sorted(comp))
    return comps


def extract_crack_connectivity(element_nodes, sdv_by_element, damage_threshold=DAMAGE_THRESHOLD,
                               boundary_pairs=None):
    """Authentic crack connectivity from SDV damage (not force-only inference).

    element_nodes:  {eid: [node ids]} of the physical (umatelem) mesh.
    sdv_by_element: {eid: [SDV values] or scalar damage} for ONE increment.
    An element is CRACKED when its damage exceeds `damage_threshold`; cracked elements are
    removed from the shared-edge adjacency graph and the intact ligament components are
    counted. Missing SDV for an element is a hard KeyError (fail-closed, never assumed intact).
    boundary_pairs: optional [{"name": ..., "a": set(nodes), "b": set(nodes)}]; a pair is
    "connected" iff one intact component touches both node sets. both_ligaments_broken is True
    iff every listed pair is disconnected (None when boundary_pairs is absent).
    """
    if not element_nodes:
        raise ValueError("extract_crack_connectivity requires a non-empty element_nodes map")
    if not sdv_by_element:
        raise ValueError("extract_crack_connectivity requires SDV values (no force-only fallback)")
    damage = {}
    for eid in element_nodes:
        if eid not in sdv_by_element:
            raise KeyError(f"SDV field missing for element {eid}: connectivity cannot be inferred")
        raw = sdv_by_element[eid]
        if isinstance(raw, (list, tuple)):
            if not raw:
                raise ValueError(f"empty SDV list for element {eid}")
            idx = PHASE_DAMAGE_SDV_INDEX - 1
            damage[eid] = float(raw[idx]) if len(raw) > idx else float(max(raw))
        else:
            damage[eid] = float(raw)
    intact = {eid for eid, d in damage.items() if d <= damage_threshold}
    cracked = set(element_nodes) - intact
    comps = _components(intact, _edge_adjacency(element_nodes))
    result = {"n_elements": len(element_nodes), "n_cracked": len(cracked), "n_intact": len(intact),
              "n_components": len(comps),
              "component_sizes": sorted((len(c) for c in comps), reverse=True),
              "damage_threshold": damage_threshold,
              "sdv_index_used": PHASE_DAMAGE_SDV_INDEX,
              "cracked_elements": sorted(cracked)}
    if not boundary_pairs:
        result["boundary_connectivity"] = {}
        result["both_ligaments_broken"] = None
        return result
    conn = {}
    for pair in boundary_pairs:
        a, b = set(pair["a"]), set(pair["b"])
        hit = None
        for ci, comp in enumerate(comps):
            touched = set()
            for e in comp:
                touched.update(element_nodes[e])
            if touched & a and touched & b:
                hit = ci
                break
        conn[pair["name"]] = {"connected": hit is not None, "component_index": hit}
    result["boundary_connectivity"] = conn
    result["both_ligaments_broken"] = all(not v["connected"] for v in conn.values())
    return result


def extract_odb_connectivity(odb_path, increment, element_set="umatelem", sdv_name=None,
                             boundary_pairs=None, damage_threshold=DAMAGE_THRESHOLD):
    """ODB front-end for extract_crack_connectivity (needs Abaqus Python; not plain CPython).

    Raises NotImplementedError with the reason when the ODB is absent (solve not run) instead of
    falling back to force-only inference.
    """
    if not odb_path or not os.path.isfile(odb_path):
        raise NotImplementedError(
            "SDV crack-connectivity extraction requires a completed forward-solve ODB; none "
            f"available at {odb_path!r} (forward solve NOT run in this correction; 0 PBS). "
            "Force-only severance remains necessary-but-insufficient until then.")
    raise NotImplementedError(
        "ODB reader prepared for Abaqus Python only: openOdb -> frame `increment` -> field "
        f"{sdv_name or 'SDV' + str(PHASE_DAMAGE_SDV_INDEX)} on ELSET {element_set} -> element "
        "connectivity -> extract_crack_connectivity(element_nodes, sdv_by_element, "
        "boundary_pairs=...). Not executable in plain CPython; no ODB was read.")


def _self_check():
    """Offline invariants (no ODB, no solve): chronological order, turning points, SDV connectivity."""
    import tempfile
    # RIKS path: u2 rises to 1.0, reverses to 0.9, rises again -- LPF keeps increasing throughout.
    rows = [(2, 1, 0.10, 0.10, 2.0, 0.0), (2, 2, 0.20, 0.50, 4.0, 0.0), (2, 3, 0.30, 1.00, 5.0, 0.0),
            (2, 4, 0.40, 1.00, 4.8, 0.1), (2, 5, 0.50, 0.90, 4.0, 0.2), (2, 6, 0.60, 0.90, 3.8, 0.3),
            (2, 7, 0.70, 1.20, 3.0, 0.4)]
    turns = detect_turning_points(rows)
    assert len(turns) == 2, turns  # repeated u2=1.00 and repeated u2=0.90 runs
    assert turns[0]["u2_mm"] == 1.00 and turns[0]["lpf_last"] > turns[0]["lpf_first"]
    assert turns[0]["direction_change"] is True  # up -> down at 1.00
    assert turns[1]["u2_mm"] == 0.90 and turns[1]["direction_change"] is True  # down -> up at 0.90
    # NOT u2-sorted: a u2 sort would reorder inc 7 before inc 4 and merge the branches.
    assert [r[1] for r in rows] == [1, 2, 3, 4, 5, 6, 7]
    brs = split_branches(rows)
    assert len(brs) == 3 and [b[-1][1] for b in brs[:-1]] == [4, 6], brs
    # Ambiguity at u2 = 0.90 (loading branch AND the reversal point) is reported, never averaged.
    cmp_rows = matched_compare(rows, rows, [0.90, 0.25])
    amb = [r for r in cmp_rows if r["u2_mm"] == 0.90]
    assert amb and all(r["RF2_B45K_RIKS_kN"] is None for r in amb), amb
    assert amb[0]["RF2_B45K_RIKS_kN_n_branch_hits"] >= 2, amb
    unamb = [r for r in cmp_rows if r["u2_mm"] == 0.25]
    assert unamb and unamb[0]["RF2_B45K_RIKS_kN"] is not None, unamb
    # classify: terminal RF2 below 5 % of peak, but force-only is NOT reported as severed.
    low_rows = rows[:-1] + [(2, 7, 0.70, 1.20, 0.1, 0.9)]
    assert classify(rows, peak_rf2=5.0)["severed_by_force"] is False  # terminal RF2=3.0 kN
    cl = classify(low_rows, peak_rf2=5.0)
    assert cl["severed_by_force"] is True and cl["severed"] is None
    cl2 = classify(low_rows, peak_rf2=5.0, connectivity={"both_ligaments_broken": True})
    assert cl2["severed"] is True
    cl3 = classify(low_rows, peak_rf2=5.0, connectivity={"both_ligaments_broken": False})
    assert cl3["severed"] is False
    # SDV connectivity: 3x1 quad strip (nodes 1-4 bottom, 5-8 top), middle element cracked
    # -> 2 components and the left/right boundary pair disconnected.
    nodes = {1: [1, 2, 6, 5], 2: [2, 3, 7, 6], 3: [3, 4, 8, 7]}
    sdv_intact = {1: [0.0] * 13 + [0.01], 2: [0.0] * 13 + [0.01], 3: [0.0] * 13 + [0.01]}
    pairs = [{"name": "ligament", "a": {1, 5}, "b": {4, 8}}]
    c0 = extract_crack_connectivity(nodes, sdv_intact, boundary_pairs=pairs)
    assert c0["n_cracked"] == 0 and c0["n_components"] == 1
    assert c0["both_ligaments_broken"] is False and c0["boundary_connectivity"]["ligament"]["connected"]
    sdv_crack = {**sdv_intact, 2: [0.0] * 13 + [0.999]}
    c1 = extract_crack_connectivity(nodes, sdv_crack, boundary_pairs=pairs)
    assert c1["n_cracked"] == 1 and c1["n_components"] == 2
    assert c1["both_ligaments_broken"] is True
    # SDV index 14 is used (a low SDV1 must not mask high SDV14).
    c2 = extract_crack_connectivity(nodes, {**sdv_intact, 2: [0.0] * 13 + [0.95]})
    assert c2["n_cracked"] == 1
    try:
        extract_crack_connectivity(nodes, {1: [0.0] * 14})
        raise AssertionError("missing SDV must be fail-closed")
    except KeyError:
        pass
    try:
        extract_crack_connectivity(nodes, {})
        raise AssertionError("no SDV must be fail-closed")
    except ValueError:
        pass
    # ODB front-end must refuse rather than infer from force.
    with tempfile.TemporaryDirectory() as td:
        try:
            extract_odb_connectivity(os.path.join(td, "absent.odb"), increment=1)
            raise AssertionError("absent ODB must raise NotImplementedError")
        except NotImplementedError as exc:
            assert "none available" in str(exc)
    # UEL substitution is declared in constants.
    assert (UEL_SHA_HISTORICAL_REF_B, UEL_SHA_CURRENT) == ("E5C98B6F", "CE8D5EDC")
    assert UEL_SHA_CURRENT_FULL.startswith(UEL_SHA_CURRENT) and len(UEL_SHA_CURRENT_FULL) == 64
    return True


if __name__ == "__main__":
    import sys
    if "--self-check" in sys.argv[1:]:
        _self_check()
        print("extract_forward_solve self-check: PASS")
    else:
        print(json.dumps({"extractor": "A4_B45K_HARVEST_EXTRACT_CORRECTION_V1",
                          "uel_historical_ref_b": UEL_SHA_HISTORICAL_REF_B,
                          "uel_current": UEL_SHA_CURRENT,
                          "uel_substitution_declared": UEL_SUBSTITUTION_DECLARED,
                          "api": ["classify", "detect_turning_points", "split_branches",
                                  "matched_compare", "extract_crack_connectivity",
                                  "extract_odb_connectivity"]}, indent=1))
