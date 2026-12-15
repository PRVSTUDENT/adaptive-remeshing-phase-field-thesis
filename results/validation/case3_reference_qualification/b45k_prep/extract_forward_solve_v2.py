"""B45K forward-solve post-processing V2 (offline module; NO execution, NO PBS, NO SSH).

Supersedes the post-processing gaps recorded in ORCH41-B45K-16 and ORCH44 (H43 remaining
items) of `extract_forward_solve.py` (kept unchanged as historical evidence):

  1. authentic ODB damage-connectivity extraction   -> extract_odb_connectivity_v2 /
        AbaqusOdbBackend (real odbAccess only; plain CPython raises instead of guessing)
  2. SDV / output ABI authentication                -> authenticate_output_abi,
        authenticate_sdv_vector, parse_deck_output_requests
  3. repeated-displacement branch handling           -> detect_repeated_displacement,
        split_branches_v2, branch_peaks, matched_compare_v2 (+ first_force_satisfied field)
  4. conjunctive severance (topology + ligament + RF) -> evaluate_severance,
        evaluate_ligament (three-valued; force-only is NEVER reported as severed)

Honesty boundaries (NOT qualified here)
---------------------------------------
* No B45K forward solve has been executed; there is no ODB, no SDV field, no RF/U2 table
  from a real run. Every numeric fixture in this module and in its tests is SYNTHETIC and
  is labelled as such; synthetic success is NOT B45K validation.
* The registered criterion parameters that are not yet scientifically registered
  (damage thresholds {0.5, 0.9}, ligament_frac 0.10, corridor definitions, boundary
  pairs) have NO qualified values for B45K. They must be supplied through an explicit
  registry; when absent the affected criterion is UNDETERMINED, never silently satisfied.
* `extract_odb_connectivity_v2` needs Abaqus Python (`odbAccess`); it cannot run in plain
  CPython. Nothing here was executed against an ODB.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re

# --------------------------------------------------------------------------- pinned identities
UEL_SHA_HISTORICAL_REF_B = "E5C98B6F"
UEL_SHA_CURRENT_FULL = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
INPUT_SHA_CURRENT_FULL = "B3E2494AD4953AC9F0C2A9DFBDB09CD77BAB1CB80F123B0DAB74DE215EE632C9"

# ABI of f42_mixed_uel.for (CE8D5EDC) read from the source header, lines 27-61 of the frozen file:
#   phase elements  JTYPE 1,3 : SVARS(13..14)=d_avg, SVARS(14)=d_avg, SVARS(15)=g(d)
#   mech  elements  JTYPE 2,4 : SVARS(14)=d, SVARS(15)=g(d)
#   companion visualizer UMAT : STATEV(1)=d, STATEV(14)=d, STATEV(15)=g(d)
# so SDV component 14 carries the phase-field damage d in both UEL SVARS and visualizer STATEV.
SDV_DAMAGE_INDEX = 14
SDV_COMPONENTS_EXPECTED = 20

# Default registered-criterion parameters (the force fraction is the existing registered
# 0.05; the damage thresholds and ligament fraction are the PROPOSED values of
# B45K_SEVERANCE_CORRECTION_PROPOSAL.json and are NOT yet scientifically registered).
DEFAULT_REGISTRY = {
    "force_frac": 0.05,
    "damage_thresholds": (0.5, 0.9),
    "ligament_frac": 0.10,
    "damage_sdv_index": SDV_DAMAGE_INDEX,
    "sdv_components_expected": SDV_COMPONENTS_EXPECTED,
    "sdv_abi_authenticated": False,   # set True only by authenticate_output_abi() on real source
    "parameters_registered": False,   # thresholds/ligament_frac are proposals, not registered
}


# =========================================================================== small helpers
def _sign(x, tol=0.0):
    return 0 if abs(x) <= tol else (1 if x > 0 else -1)


def normalize_row(row):
    """Accept the V1 tuple (step, inc, lpf, u2, rf2, max_damage) or a dict row."""
    if isinstance(row, dict):
        return {
            "step": int(row["step"]), "inc": int(row["inc"]),
            "lpf": float(row["lpf"]), "u2": float(row["u2"]), "rf2": float(row["rf2"]),
            "max_damage": float(row.get("max_damage", 0.0)),
        }
    if len(row) < 5:
        raise ValueError("rfu row needs at least (step, inc, lpf, u2, rf2)")
    return {"step": int(row[0]), "inc": int(row[1]), "lpf": float(row[2]),
            "u2": float(row[3]), "rf2": float(row[4]),
            "max_damage": float(row[5]) if len(row) > 5 else 0.0}


def _rows(rows):
    return [normalize_row(r) for r in rows]


def _key(row):
    return (row["step"], row["inc"])


def arc_length_series(rows):
    """Cumulative path parameter s (proxy: Euclidean step in (u2, lpf) space).

    The RIKS arc length itself is not written to the .dat, so this is declared as a proxy
    ordering parameter only; chronological (step, inc) remains the sole ordering authority.
    """
    out, s, prev = [], 0.0, None
    for r in rows:
        if prev is not None:
            s += math.hypot(r["u2"] - prev["u2"], r["lpf"] - prev["lpf"])
        out.append(s)
        prev = r
    return out


# =========================================================================== branch handling
def detect_repeated_displacement(rows):
    """Segments of consecutive accepted increments with an IDENTICAL u2.

    Repeated displacement is the signature of a RIKS turning point / plateau: the arc-length
    parameter (LPF) keeps changing while the prescribed displacement stays the same. Such
    runs are reported verbatim and are never collapsed, averaged or re-ordered.
    """
    rs = _rows(rows)
    segments, start = [], 0
    for i in range(1, len(rs) + 1):
        if i == len(rs) or rs[i]["u2"] != rs[start]["u2"]:
            if i - start > 1:
                segments.append({
                    "first_index": start, "last_index": i - 1,
                    "u2_mm": rs[start]["u2"], "n_increments": i - start,
                    "lpf_first": rs[start]["lpf"], "lpf_last": rs[i - 1]["lpf"],
                    "lpf_changed": rs[i - 1]["lpf"] != rs[start]["lpf"],
                    "step_inc": [_key(r) for r in rs[start:i]],
                })
            start = i
    return segments


def split_branches_v2(rows):
    """Split the chronological path at u2 direction reversals. Returns list of index lists."""
    rs = _rows(rows)
    if not rs:
        return []
    branches, current = [], [0]
    prev_dir = 0
    for i in range(1, len(rs)):
        d = _sign(rs[i]["u2"] - rs[i - 1]["u2"])
        if d != 0 and prev_dir != 0 and d != prev_dir:
            branches.append(current)
            current = [i]
        else:
            current.append(i)
        if d != 0:
            prev_dir = d
    branches.append(current)
    return branches


def branch_peaks(rows):
    """Per-branch peak RF2 and the running (up-to-increment) peak. Never u2-sorted."""
    rs = _rows(rows)
    peaks, running, rmax = [], [], -math.inf
    for idxs in split_branches_v2(rs):
        bmax = max(rs[i]["rf2"] for i in idxs)
        peaks.append({"branch": len(peaks), "indices": idxs, "first_step_inc": _key(rs[idxs[0]]),
                      "last_step_inc": _key(rs[idxs[-1]]),
                      "peak_rf2_kN": bmax})
    # running peak per increment (chronological, not per-branch restart)
    for r in rs:
        rmax = max(rmax, r["rf2"])
        running.append(rmax)
    return peaks, running


def peak_rf2_overall(rows):
    rs = _rows(rows)
    if not rs:
        raise ValueError("peak_rf2_overall requires at least one accepted increment")
    return max(r["rf2"] for r in rs)


def force_ratio(rf2, peak_rf2):
    """Positive force ratio rf2/peak (0 when peak <= 0; raises on non-finite input)."""
    if not math.isfinite(rf2) or not math.isfinite(peak_rf2):
        raise ValueError("non-finite force input")
    if peak_rf2 <= 0:
        return 0.0
    return rf2 / peak_rf2


def matched_compare_v2(ref_rows, mc_rows, grid):
    """Branch-aware matched comparison at a prescribed u2 grid.

    Interpolation is piecewise inside each monotone-u2 branch; a grid point covered by more
    than one branch is reported AMBIGUOUS with every candidate listed (never averaged).
    LPF range and the arc-length proxy s range are reported with each branch hit.
    """
    def prepared(rows):
        rs = _rows(rows)
        s = arc_length_series(rs)
        out = []
        for bi, idxs in enumerate(split_branches_v2(rs)):
            xs = [rs[i]["u2"] for i in idxs]
            ys = [rs[i]["rf2"] for i in idxs]
            lp = [rs[i]["lpf"] for i in idxs]
            ss = [s[i] for i in idxs]
            out.append({"branch": bi, "u2": xs, "rf2": ys, "lpf": lp, "s": ss,
                        "step_inc": [_key(rs[i]) for i in idxs]})
        return out

    def interp(x, xs, ys):
        for a in range(len(xs) - 1):
            if (xs[a] <= x <= xs[a + 1]) or (xs[a + 1] <= x <= xs[a]):
                dx = xs[a + 1] - xs[a]
                if dx == 0:
                    return ys[a]
                t = (x - xs[a]) / dx
                return ys[a] + t * (ys[a + 1] - ys[a])
        return None

    ref_b, mc_b = prepared(ref_rows), prepared(mc_rows)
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
                        hits.append({"branch": br["branch"], "value": br["rf2"][0],
                                     "lpf": br["lpf"][0], "s": br["s"][0]})
                    continue
                if u < min(xs) or u > max(xs):
                    continue
                val = interp(u, xs, br["rf2"])
                if val is None:
                    continue
                # LPF / s at the hit via the same monotone-u2 branch
                lpf_at = interp(u, xs, br["lpf"])
                s_at = interp(u, xs, br["s"])
                hits.append({"branch": br["branch"], "value": val,
                             "lpf_range": [min(br["lpf"]), max(br["lpf"])],
                             "lpf_at_u2": lpf_at, "s_at_u2": s_at})
            uniq = {round(h["value"], 12) for h in hits}
            rec[key] = hits[0]["value"] if len(hits) == 1 else None
            rec[key + "_branch"] = hits[0]["branch"] if len(hits) == 1 else None
            rec[key + "_n_branch_hits"] = len(hits)
            rec[key + "_unique_value_count"] = len(uniq)
            if len(hits) > 1:
                rec[key + "_ambiguous_branches"] = hits
        a, b = rec["RF2_B45K_RIKS_kN"], rec["RF2_MethodC_envelope_kN"]
        rec["pct_diff_B45K_vs_MC"] = None if (a is None or not b) else 100.0 * (a - b) / b
        out.append(rec)
    return out


# =========================================================================== ABI authentication
def _sha256_text(text):
    if isinstance(text, bytes):
        return hashlib.sha256(text).hexdigest().upper()
    return hashlib.sha256(text.encode("utf-8")).hexdigest().upper()


def parse_deck_output_requests(deck_text):
    """Parse *OUTPUT / *ELEMENT OUTPUT / *NODE OUTPUT / *NODE PRINT blocks.

    Returns {"element_output": [{"elset": str|None, "variables": [...]}],
             "node_output": [...], "node_print": [{"nset": str|None, "variables": [...]}]}
    Lines beginning with '**' are comments; a new keyword line closes the current block.
    """
    lines = deck_text.splitlines()
    out = {"element_output": [], "node_output": [], "node_print": []}
    i = 0
    while i < len(lines):
        raw = lines[i].strip()
        if not raw or raw.startswith("**"):
            i += 1
            continue
        if not raw.startswith("*"):
            i += 1
            continue
        head = raw.upper()
        kind = None
        if head.startswith("*ELEMENT OUTPUT"):
            kind = "element_output"
        elif head.startswith("*NODE OUTPUT"):
            kind = "node_output"
        elif head.startswith("*NODE PRINT"):
            kind = "node_print"
        if kind is None:
            i += 1
            continue
        key = "elset" if kind == "element_output" else ("nset" if kind == "node_output" else "nset")
        m = re.search(r"(ELSET|NSET)\s*=\s*([A-Za-z0-9_]+)", raw, re.I)
        entry = {key: (m.group(2) if m else None), "variables": []}
        j = i + 1
        while j < len(lines):
            ln = lines[j].strip()
            if not ln or ln.startswith("**"):
                j += 1
                continue
            if ln.startswith("*"):
                break
            entry["variables"].extend(v.strip().upper() for v in ln.split(",") if v.strip())
            j += 1
        out[kind].append(entry)
        i = j
    return out


def authenticate_output_abi(deck_text, uel_text, expected_uel_sha256=UEL_SHA_CURRENT_FULL,
                            required_elset="umatelem", damage_index=SDV_DAMAGE_INDEX,
                            components_expected=SDV_COMPONENTS_EXPECTED):
    """Authenticate the SDV/output ABI from the actual deck and UEL source bytes.

    Checks (all fail-closed, each recorded):
      A1 UEL source SHA-256 equals the pinned frozen identity (never E5C98B6F);
      A2 the deck requests SDV on ELEMENT OUTPUT for the required element set;
      A3 both steps request element output (so field frames exist in Step-1 and Step-2);
      A4 the UEL source writes the damage component at SDV index `damage_index`
         (SVARS(14) for the phase/mech UEL elements and STATEV(14) for the visualizer UMAT);
      A5 the declared SDV component count is consistent with the index (>= index).
    Returns a dict with `authenticated` (bool) and every sub-check. Authenticated only
    means the ABI of the local source/deck is consistent; it says nothing about an ODB.
    """
    checks = {}
    uel_sha = _sha256_text(uel_text)
    checks["A1_uel_sha256_matches_frozen"] = (uel_sha == expected_uel_sha256)
    checks["A1_uel_sha256"] = uel_sha
    checks["A1_is_historical_ref_b"] = (uel_sha.startswith(UEL_SHA_HISTORICAL_REF_B))

    req = parse_deck_output_requests(deck_text)
    sdv_elsets = [e["elset"] for e in req["element_output"]
                  if "SDV" in e["variables"]]
    checks["A2_sdv_requested_on_element_output"] = bool(sdv_elsets)
    checks["A2_sdv_elsets"] = sdv_elsets
    checks["A2_required_elset_has_sdv"] = any(
        (elset or "").upper() == required_elset.upper() for elset in sdv_elsets)
    checks["A3_element_output_blocks"] = len(req["element_output"])
    checks["A3_both_steps_request_element_sdv"] = (
        sum(1 for e in req["element_output"] if "SDV" in e["variables"]) >= 2)

    uel_up = uel_text.upper() if isinstance(uel_text, str) else ""
    n = damage_index
    checks["A4_uel_declares_svars_damage_index"] = bool(
        re.search(r"SVARS\s*\(\s*%d\s*\)\s*=" % n, uel_up))
    checks["A4_uel_declares_statev_damage_index"] = bool(
        re.search(r"STATEV\s*\(\s*%d\s*\)\s*=" % n, uel_up))
    checks["A4_uel_header_maps_damage_to_index"] = bool(
        re.search(r"SVARS\s*\(\s*%d\s*\)\s*=\s*(D_AVG|D_VAL)" % n, uel_up)
        or re.search(r"STATEV\s*\(\s*%d\s*\)\s*=\s*(D_AVG|D_VAL|PHASE-FIELD\s+D)" % n, uel_up))
    checks["A5_sdv_components_expected"] = components_expected
    checks["A5_index_within_components"] = 1 <= n <= components_expected
    checks["damage_sdv_index"] = n
    required_checks = (
        "A1_uel_sha256_matches_frozen", "A2_sdv_requested_on_element_output",
        "A2_required_elset_has_sdv", "A3_both_steps_request_element_sdv",
        "A4_uel_declares_svars_damage_index", "A4_uel_declares_statev_damage_index",
        "A5_index_within_components")
    checks["authenticated"] = all(checks[k] for k in required_checks)
    checks["failure_reasons"] = [k for k in required_checks if checks[k] is not True]
    checks["scope_note"] = (
        "Authenticates source/deck ABI only. Does NOT authenticate an ODB, a frame or an "
        "executed run, and does not replace the frozen-UEL execution gate.")
    return checks


def authenticate_sdv_vector(vec, damage_index=SDV_DAMAGE_INDEX,
                            components_expected=SDV_COMPONENTS_EXPECTED):
    """Fail-closed check of ONE element's SDV output vector from an ODB frame."""
    if vec is None:
        raise ValueError("SDV vector is None")
    n = len(vec)
    if n < damage_index:
        raise ValueError("SDV vector shorter than damage index %d (len=%d)" % (damage_index, n))
    if components_expected is not None and n != components_expected:
        raise ValueError("SDV vector length %d != expected ABI components %d"
                         % (n, components_expected))
    d = float(vec[damage_index - 1])
    if not math.isfinite(d):
        raise ValueError("non-finite SDV damage value")
    if d < -1e-12 or d > 1.0 + 1e-9:
        raise ValueError("SDV damage value out of [0,1]: %r" % d)
    return {"n_components": n, "damage": d, "damage_index": damage_index}


# =========================================================================== connectivity (topology)
def _edge_adjacency(element_nodes):
    edges = {}
    for eid, conn in element_nodes.items():
        m = len(conn)
        if m < 3:
            raise ValueError("element %r has non-polygonal connectivity %r" % (eid, conn))
        for i in range(m):
            a, b = conn[i], conn[(i + 1) % m]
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


def extract_crack_connectivity_v2(element_nodes, sdv_by_element, thresholds=(0.5, 0.9),
                                  damage_index=SDV_DAMAGE_INDEX,
                                  components_expected=SDV_COMPONENTS_EXPECTED,
                                  boundary_pairs=None):
    """Element topology classification from SDV damage at every registered threshold.

    An element is CRACKED at threshold t when its damage d > t (strict). Cracked elements
    are removed from the shared-edge adjacency graph; the remaining intact components are
    counted. Missing SDV for any element is a hard KeyError (fail-closed, never assumed
    intact). `both_ligaments_broken` is reported per threshold; a pair is "connected" iff
    one single intact component touches both of its node sets.
    """
    if not element_nodes:
        raise ValueError("extract_crack_connectivity_v2 requires element_nodes")
    if not sdv_by_element:
        raise ValueError("extract_crack_connectivity_v2 requires SDV values (no force fallback)")
    damage = {}
    for eid in element_nodes:
        if eid not in sdv_by_element:
            raise KeyError("SDV field missing for element %r: connectivity cannot be inferred" % (eid,))
        raw = sdv_by_element[eid]
        if isinstance(raw, (list, tuple)):
            damage[eid] = authenticate_sdv_vector(raw, damage_index, components_expected)["damage"]
        else:
            damage[eid] = float(raw)
    adjacency = _edge_adjacency(element_nodes)
    per_threshold = {}
    for t in thresholds:
        intact = {eid for eid, d in damage.items() if d <= t}
        cracked = set(element_nodes) - intact
        comps = _components(intact, adjacency)
        rec = {"threshold": t, "n_elements": len(element_nodes),
               "n_cracked": len(cracked), "n_intact": len(intact),
               "n_components": len(comps),
               "component_sizes": sorted((len(c) for c in comps), reverse=True),
               "cracked_elements": sorted(cracked)}
        if not boundary_pairs:
            rec["boundary_connectivity"] = {}
            rec["both_ligaments_broken"] = None
        else:
            conn, touched_cache = {}, {}
            for ci, comp in enumerate(comps):
                touched = set()
                for e in comp:
                    touched.update(element_nodes[e])
                touched_cache[ci] = touched
            for pair in boundary_pairs:
                a, b = set(pair["a"]), set(pair["b"])
                hit = None
                for ci, touched in touched_cache.items():
                    if touched & a and touched & b:
                        hit = ci
                        break
                conn[pair["name"]] = {"connected": hit is not None, "component_index": hit,
                                      "a_size": len(a), "b_size": len(b)}
            rec["boundary_connectivity"] = conn
            rec["both_ligaments_broken"] = all(not v["connected"] for v in conn.values())
        per_threshold[str(t)] = rec
    broken_at = [t for t, rec in per_threshold.items() if rec["both_ligaments_broken"] is True]
    topology_broken = bool(broken_at)
    return {"per_threshold": per_threshold, "thresholds_broken": broken_at,
            "topology_broken": topology_broken,
            "topology_known": bool(boundary_pairs),
            "damage_index_used": damage_index,
            "components_expected": components_expected}


# =========================================================================== ODB front end (real)
class AbaqusOdbBackend:
    """Thin odbAccess reader. Usable ONLY under Abaqus Python (never plain CPython)."""

    def __init__(self, odb_path):
        try:
            import odbAccess  # type: ignore
        except Exception as exc:  # noqa: BLE001
            raise NotImplementedError(
                "ABI ODB reader requires Abaqus Python (odbAccess unavailable: %s). No ODB "
                "was read; plain CPython cannot open an .odb." % exc) from exc
        if not odb_path or not os.path.isfile(odb_path):
            raise FileNotFoundError("ODB not found: %r" % (odb_path,))
        self._odb = odbAccess.openOdb(odb_path, readOnly=True)

    def close(self):
        self._odb.close()

    def list_steps(self):
        return list(self._odb.steps.keys())

    def list_frames(self, step):
        st = self._odb.steps[step]
        return [{"frame_id": f.frameId, "increment": getattr(f, "incrementNumber", f.frameId),
                 "time": float(f.frameValue)} for f in st.frames]

    def element_connectivity(self, instance=None, element_set=None):
        ra = self._odb.rootAssembly
        inst = ra.instances[instance] if instance else list(ra.instances.values())[0]
        labels = None
        if element_set:
            es = inst.elementSets.get(element_set) or ra.elementSets.get(element_set)
            if es is None:
                raise KeyError("element set not found in ODB: %r" % (element_set,))
            labels = {e.label for e in es.elements}
        out = {}
        for e in inst.elements:
            if labels is not None and e.label not in labels:
                continue
            out[e.label] = [int(n) for n in e.connectivity]
        if not out:
            raise ValueError("no elements read from ODB (instance=%r set=%r)" % (instance, element_set))
        return out

    def sdv_by_element(self, step, increment, instance=None, field="SDV"):
        st = self._odb.steps[step]
        frames = list(st.frames)
        frame = None
        for f in frames:
            if getattr(f, "incrementNumber", None) == increment or f.frameId == increment:
                frame = f
                break
        if frame is None:
            raise KeyError("no ODB frame with increment %r in step %r" % (increment, step))
        if field not in frame.fieldOutputs:
            raise KeyError("field %r absent from ODB frame %r" % (field, increment))
        fv = frame.fieldOutputs[field]
        out = {}
        for v in fv.values:
            if instance and getattr(v, "instance", None) is not None:
                if v.instance.name != instance:
                    continue
            out[int(v.elementLabel)] = [float(x) for x in v.data]
        if not out:
            raise ValueError("ODB field %r has no element values in frame %r" % (field, increment))
        return out


def extract_odb_connectivity_v2(odb_path, increment, step=None, instance=None,
                                element_set="umatelem", boundary_pairs=None,
                                thresholds=(0.5, 0.9), backend=None, abi=None,
                                damage_index=SDV_DAMAGE_INDEX,
                                components_expected=SDV_COMPONENTS_EXPECTED):
    """Authentic ODB -> SDV -> element-topology connectivity for ONE accepted increment.

    `backend` may be injected ONLY by offline tests (synthetic). Without a backend the real
    `odbAccess` reader is used; an absent ODB raises NotImplementedError instead of falling
    back to force-only inference (force is necessary, never sufficient).
    """
    if abi is not None and not abi.get("authenticated"):
        raise ValueError("output ABI not authenticated; refusing ODB connectivity extraction")
    if backend is None:
        if not odb_path or not os.path.isfile(odb_path):
            raise NotImplementedError(
                "SDV crack-connectivity extraction requires a completed forward-solve ODB; "
                "none available at %r (B45K forward solve NOT run; 0 PBS)." % (odb_path,))
        backend = AbaqusOdbBackend(odb_path)
        owns = True
    else:
        owns = False
    try:
        steps = list(backend.list_steps())
        if step is None:
            if not steps:
                raise ValueError("backend exposes no ODB steps")
            step = steps[-1]  # forward RIKS step is the last step
        if step not in steps:
            raise KeyError("step %r not in ODB steps %r" % (step, steps))
        element_nodes = backend.element_connectivity(instance=instance, element_set=element_set)
        sdv = backend.sdv_by_element(step, increment, instance=instance)
        res = extract_crack_connectivity_v2(
            element_nodes, sdv, thresholds=thresholds, damage_index=damage_index,
            components_expected=components_expected, boundary_pairs=boundary_pairs)
    finally:
        if owns and hasattr(backend, "close"):
            backend.close()
    res.update({"step": step, "increment": increment, "element_set": element_set,
                "backend": type(backend).__name__, "odb_path": odb_path})
    return res


# =========================================================================== ligament geometry
def element_centroids(nodes, elements):
    """Centroid of each element from its node coordinates (nodes: {nid: (x, y)})."""
    out = {}
    for eid, conn in elements.items():
        pts = [nodes[n] for n in conn]
        out[eid] = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
    return out


def parse_inp_geometry(inp, wanted_elset="umatelem", base_dir=None):
    """Parse *NODE / *ELEMENT / *ELSET from an Abaqus deck (read-only, offline).

    ELSET aliases are resolved recursively (umatelem -> All_elem -> umatelem_quad/tri).
    Returns {"nodes": {nid: (x, y)}, "elements": {eid: [nids]}, "elsets": {...}}.
    """
    if base_dir is not None or (isinstance(inp, str) and os.path.isfile(inp)):
        text = open(inp, encoding="utf-8", errors="replace").read()
    else:
        text = inp
    nodes, elements, elsets = {}, {}, {}
    lines = text.splitlines()
    i, cur_elset, cur_type = 0, None, None
    while i < len(lines):
        raw = lines[i].strip()
        if not raw or raw.startswith("**"):
            i += 1
            continue
        up = raw.upper()
        if up.startswith("*NODE") and not up.startswith("*NODE OUTPUT") and not up.startswith("*NODE PRINT"):
            m = re.search(r"NSET\s*=\s*([A-Za-z0-9_]+)", raw, re.I)
            nset = m.group(1) if m else None
            j = i + 1
            while j < len(lines):
                ln = lines[j].strip()
                if not ln or ln.startswith("**"):
                    j += 1
                    continue
                if ln.startswith("*"):
                    break
                parts = [p.strip() for p in ln.split(",")]
                if len(parts) >= 3:
                    nodes[int(parts[0])] = (float(parts[1]), float(parts[2]))
                j += 1
            i = j
            continue
        if re.match(r"\*ELEMENT\b", up) and not re.match(r"\*ELEMENT\s+(OUTPUT|MATRIX|RIGID|FILE)", up):
            m = re.search(r"ELSET\s*=\s*([A-Za-z0-9_]+)", raw, re.I)
            cur_elset = m.group(1) if m else None
            mt = re.search(r"TYPE\s*=\s*([A-Za-z0-9_]+)", raw, re.I)
            cur_type = mt.group(1).upper() if mt else None
            j = i + 1
            while j < len(lines):
                ln = lines[j].strip()
                if not ln or ln.startswith("**"):
                    j += 1
                    continue
                if ln.startswith("*"):
                    break
                parts = [p.strip() for p in ln.split(",") if p.strip()]
                if len(parts) >= 3:
                    eid = int(parts[0])
                    elements[eid] = [int(x) for x in parts[1:]]
                    if cur_elset:
                        elsets.setdefault(cur_elset, []).append(eid)
                j += 1
            i = j
            continue
        if up.startswith("*ELSET"):
            m = re.search(r"ELSET\s*=\s*([A-Za-z0-9_]+)", raw, re.I)
            name = m.group(1) if m else None
            generate = "GENERATE" in up
            refs, j = [], i + 1
            while j < len(lines):
                ln = lines[j].strip()
                if not ln or ln.startswith("**"):
                    j += 1
                    continue
                if ln.startswith("*"):
                    break
                refs.append(ln)
                j += 1
            if name:
                target = elsets.setdefault(name, [])
                for ln in refs:
                    for tok in (t.strip() for t in ln.split(",") if t.strip()):
                        if re.fullmatch(r"\d+", tok):
                            target.append(int(tok))
                        elif tok in elsets:
                            target.extend(elsets[tok])
                        else:
                            # forward reference to a later ELSET: keep alias name
                            target.append(tok)
            i = j
            continue
        i += 1
    # resolve alias names (string tokens) recursively
    names = {k: set(v) for k, v in elsets.items()}
    for name in list(names):
        changed, guard = True, 0
        while changed and guard < 20:
            changed, guard = False, guard + 1
            new = set()
            for tok in names[name]:
                if isinstance(tok, str) and tok in names:
                    new.update(names[tok])
                    changed = True
                elif isinstance(tok, int):
                    new.add(tok)
            names[name] = new
    wanted = None
    for k, v in names.items():
        if k.upper() == str(wanted_elset).upper():
            wanted = sorted(x for x in v if isinstance(x, int))
            break
    return {"nodes": nodes, "elements": elements,
            "elsets": {k: sorted(x for x in v if isinstance(x, int)) for k, v in names.items()},
            "wanted_elset": wanted_elset,
            "wanted_element_ids": wanted}


def corridor_width(centroids, intact, corridor):
    """2-D corridor cross-section width of the intact element set.

    corridor = {"name", "longitudinal_axis": "x"|"y", "longitudinal_range": [lo, hi],
                "transverse_range": [lo, hi], "n_bins": int}
    For each bin along the longitudinal axis the transverse extent (max-min centroid
    coordinate) of the intact elements in that bin is measured; the corridor width is the
    minimum over bins (a bin with no intact element has width 0.0). Representation is
    centroid/extent only (a mesh metric, reported with its element counts).
    """
    axis = corridor["longitudinal_axis"].lower()
    ti = 1 if axis == "x" else 0
    li = 0 if axis == "x" else 1
    lo, hi = corridor["longitudinal_range"]
    tlo, thi = corridor["transverse_range"]
    n_bins = int(corridor.get("n_bins", 20))
    if n_bins < 1 or hi <= lo:
        raise ValueError("invalid corridor definition for %r" % (corridor.get("name"),))
    width = (hi - lo) / n_bins
    bins = []
    for b in range(n_bins):
        blo, bhi = lo + b * width, lo + (b + 1) * width
        sel = []
        for eid, c in centroids.items():
            if eid not in intact:
                continue
            if not (blo <= c[li] <= bhi):
                continue
            if not (tlo <= c[ti] <= thi):
                continue
            sel.append(c[ti])
        bins.append({"bin": b, "range": [blo, bhi], "n_intact": len(sel),
                     "width": (max(sel) - min(sel)) if len(sel) >= 2 else 0.0})
    return {"name": corridor.get("name"), "counts_per_bin": [b["n_intact"] for b in bins],
            "widths_per_bin": [b["width"] for b in bins],
            "min_width": min(b["width"] for b in bins),
            "n_bins": n_bins}


def evaluate_ligament(centroids, intact, corridors, w0_by_corridor, ligament_frac):
    """LIGAMENT criterion: remaining minimum corridor width <= ligament_frac * w0_min.

    w0_by_corridor must come from the registered registry (measured on the initial,
    undamaged mesh). If it is missing the criterion is UNDETERMINED (ligament_ok = None).
    """
    if not corridors:
        return {"ligament_ok": None, "reason": "no corridor registry supplied",
                "corridors": {}}
    widths = {}
    for c in corridors:
        widths[c["name"]] = corridor_width(centroids, intact, c)
    if not w0_by_corridor or any(n not in w0_by_corridor for n in widths):
        return {"ligament_ok": None, "reason": "w0_by_corridor incomplete/unregistered",
                "corridors": widths}
    w0_min = min(float(w0_by_corridor[n]) for n in widths)
    rem_min = min(w["min_width"] for w in widths.values())
    ok = bool(rem_min <= float(ligament_frac) * w0_min)
    return {"ligament_ok": ok, "w0_min": w0_min, "remaining_min_width": rem_min,
            "ligament_frac": ligament_frac, "threshold_width": float(ligament_frac) * w0_min,
            "corridors": widths}


# =========================================================================== conjunctive severance
def evaluate_severance(rows, connectivity_by_key=None, ligament_by_key=None,
                       registry=None, peak_reference=None):
    """Conjunctive, branch-aware, three-valued severance verdict.

    severed        := FORCE AND TOPOLOGY AND LIGAMENT   -> "SEVERED" (first qualifying inc.)
    not_severed    := NOT FORCE                        -> "NOT_SEVERED"
    otherwise      :=                                   -> "UNDETERMINED_FORCE_ONLY"
    FORCE  : rf2 < force_frac * running_peak_rf2 (peak up to and including this increment,
             chronological accepted order; never u2-sorted).
    TOPOLOGY / LIGAMENT come per increment from extract_crack_connectivity_v2 /
           evaluate_ligament; missing evidence is UNKNOWN (None), never True.
    """
    reg = dict(DEFAULT_REGISTRY)
    if registry:
        reg.update(registry)
    rs = _rows(rows)
    if not rs:
        raise ValueError("evaluate_severance requires at least one accepted increment")
    connectivity_by_key = connectivity_by_key or {}
    ligament_by_key = ligament_by_key or {}
    _, running = branch_peaks(rs)
    force_frac = float(reg["force_frac"])

    per_increment, first_force, first_sev = [], None, None
    for idx, r in enumerate(rs):
        pk = running[idx]
        fr = force_ratio(r["rf2"], pk)
        force_ok = bool(fr < force_frac)
        key = _key(r)
        cx = connectivity_by_key.get(key) or connectivity_by_key.get(idx)
        lg = ligament_by_key.get(key) or ligament_by_key.get(idx)
        to_broken = None if cx is None else cx.get("topology_broken")
        lig_ok = None if lg is None else lg.get("ligament_ok")
        rec = {"step": r["step"], "inc": r["inc"], "lpf": r["lpf"], "u2": r["u2"],
               "rf2": r["rf2"], "running_peak_rf2": pk, "force_ratio": fr,
               "force_ok": force_ok, "topology_broken": to_broken, "ligament_ok": lig_ok,
               "thresholds_broken": (cx or {}).get("thresholds_broken")}
        per_increment.append(rec)
        if force_ok and first_force is None:
            first_force = idx
        if force_ok and to_broken is True and lig_ok is True and first_sev is None:
            first_sev = idx

    terminal = per_increment[-1]
    peak = peak_reference if peak_reference is not None else max(runn for runn in running)
    out = {
        "n_accepted": len(rs),
        "peak_rf2_kn": peak,
        "terminal": terminal,
        "force_ratio_terminal": terminal["force_ratio"],
        "severed_by_force": terminal["force_ok"],
        "first_force_satisfied": None if first_force is None else per_increment[first_force],
        "first_severance": None if first_sev is None else per_increment[first_sev],
        "conjunctive_verdict": None,
        "registry_used": {
            "force_frac": force_frac, "damage_thresholds": tuple(reg["damage_thresholds"]),
            "ligament_frac": reg["ligament_frac"],
            "parameters_registered": bool(reg.get("parameters_registered")),
            "sdv_abi_authenticated": bool(reg.get("sdv_abi_authenticated")),
        },
        "per_increment": per_increment,
    }
    if first_sev is not None:
        out["conjunctive_verdict"] = "SEVERED"
        out["severed"] = True
    elif first_force is None:
        out["conjunctive_verdict"] = "NOT_SEVERED"
        out["severed"] = False
        out["note"] = "FORCE criterion never satisfied (necessary condition not reached)."
    else:
        out["conjunctive_verdict"] = "UNDETERMINED_FORCE_ONLY"
        out["severed"] = None
        f = per_increment[first_force]
        reasons = []
        if f["topology_broken"] is not True:
            reasons.append("topology_broken=%r" % (f["topology_broken"],))
        if f["ligament_ok"] is not True:
            reasons.append("ligament_ok=%r" % (f["ligament_ok"],))
        out["undetermined_reason"] = "; ".join(reasons)
        out["note"] = ("Force criterion satisfied but the conjunctive topology/ligament "
                       "criteria are not both established: force-only is NEVER severance.")
    out["verdict_scope"] = (
        "SYNTHETIC-INPUT-CAPABLE offline classifier; B45K remains unqualified until a real "
        "ODB SDV field, registered thresholds/corridors and authenticated ABI exist.")
    return out


# =========================================================================== offline self-check
def _self_check():
    """SYNTHETIC fixtures only (labelled) + read-only authentic deck/UEL ABI check."""
    # --- SYNTHETIC RIKS path: u2 rises to 1.0, holds, reverses to 0.9, rises again.
    rows = [(2, 1, 0.10, 0.10, 2.0, 0.0), (2, 2, 0.20, 0.50, 4.0, 0.0),
            (2, 3, 0.30, 1.00, 5.0, 0.0), (2, 4, 0.40, 1.00, 4.8, 0.1),
            (2, 5, 0.50, 0.90, 4.0, 0.2), (2, 6, 0.60, 0.90, 3.8, 0.3),
            (2, 7, 0.70, 1.20, 0.1, 0.9)]
    plateaus = detect_repeated_displacement(rows)
    assert len(plateaus) == 2, plateaus
    assert plateaus[0]["u2_mm"] == 1.00 and plateaus[0]["lpf_changed"] is True
    assert plateaus[1]["u2_mm"] == 0.90 and plateaus[1]["n_increments"] == 2
    brs = split_branches_v2(rows)
    assert len(brs) == 3 and brs[0] == [0, 1, 2, 3] and brs[2] == [6], brs
    peaks, running = branch_peaks(rows)
    assert peaks[0]["peak_rf2_kN"] == 5.0 and peaks[-1]["peak_rf2_kN"] == 0.1
    assert running[-1] == 5.0
    # --- SYNTHETIC matched compare: u2=0.90 is on two branches -> AMBIGUOUS
    cmp_rows = matched_compare_v2(rows, rows, [0.10, 0.90])
    amb = [r for r in cmp_rows if r["u2_mm"] == 0.90][0]
    assert amb["RF2_B45K_RIKS_kN"] is None and amb["RF2_B45K_RIKS_kN_n_branch_hits"] >= 2
    # --- SYNTHETIC SDV connectivity: 3x1 quad strip, middle element cracked at 0.9 only
    nodes = {1: [1, 2, 6, 5], 2: [2, 3, 7, 6], 3: [3, 4, 8, 7]}
    base = [0.0] * (SDV_DAMAGE_INDEX - 1) + [0.01] + [0.0] * (SDV_COMPONENTS_EXPECTED - SDV_DAMAGE_INDEX)
    sdv_intact = {1: list(base), 2: list(base), 3: list(base)}
    pairs = [{"name": "ligament", "a": {1, 5}, "b": {4, 8}}]
    c0 = extract_crack_connectivity_v2(nodes, sdv_intact, thresholds=(0.5, 0.9),
                                       boundary_pairs=pairs)
    assert c0["topology_broken"] is False and c0["per_threshold"]["0.9"]["n_cracked"] == 0
    sdv_mid = dict(sdv_intact)
    mid = list(base); mid[SDV_DAMAGE_INDEX - 1] = 0.6
    sdv_mid[2] = mid
    c1 = extract_crack_connectivity_v2(nodes, sdv_mid, thresholds=(0.5, 0.9), boundary_pairs=pairs)
    assert c1["per_threshold"]["0.9"]["both_ligaments_broken"] is False  # 0.6 <= 0.9 intact
    assert c1["per_threshold"]["0.5"]["both_ligaments_broken"] is True   # 0.6 > 0.5 cracked
    assert c1["thresholds_broken"] == ["0.5"] and c1["topology_broken"] is True
    sdv_hot = dict(sdv_intact)
    hot = list(base); hot[SDV_DAMAGE_INDEX - 1] = 0.99
    sdv_hot[2] = hot
    c2 = extract_crack_connectivity_v2(nodes, sdv_hot, thresholds=(0.5, 0.9), boundary_pairs=pairs)
    assert sorted(c2["thresholds_broken"]) == ["0.5", "0.9"]
    # fail-closed: missing SDV element / short SDV vector
    try:
        extract_crack_connectivity_v2(nodes, {1: base})
        raise AssertionError("missing SDV must be fail-closed")
    except KeyError:
        pass
    try:
        authenticate_sdv_vector([0.0] * 5)
        raise AssertionError("short SDV vector must be rejected")
    except ValueError:
        pass
    # --- SYNTHETIC ligament corridor: 3-element row, corridor width drops to 0 after crack
    centroids = {1: (0.5, 0.5), 2: (0.5, 1.5), 3: (1.5, 0.5), 4: (1.5, 1.5)}
    corridor = {"name": "boundary strip", "longitudinal_axis": "x",
                "longitudinal_range": [0.0, 2.0], "transverse_range": [0.0, 2.0], "n_bins": 2}
    w_all = corridor_width(centroids, {1, 2, 3, 4}, corridor)
    assert abs(w_all["min_width"] - 1.0) < 1e-9, w_all
    w_cut = corridor_width(centroids, {1, 3}, corridor)
    assert w_cut["min_width"] == 0.0 and w_cut["n_bins"] == 2
    lig_ok = evaluate_ligament(centroids, {1, 3}, [corridor], {"boundary strip": 1.0}, 0.10)
    assert lig_ok["ligament_ok"] is True
    lig_na = evaluate_ligament(centroids, {1, 3}, [corridor], {}, 0.10)
    assert lig_na["ligament_ok"] is None
    # --- SYNTHETIC conjunctive verdicts (the four ORCH44/H43 cases)
    low_rows = rows[:-1] + [(2, 7, 0.70, 1.20, 0.1, 0.9)]
    force_only = evaluate_severance(low_rows)  # no connectivity/ligament evidence
    assert force_only["conjunctive_verdict"] == "UNDETERMINED_FORCE_ONLY"
    assert force_only["severed"] is None and force_only["severed_by_force"] is True
    assert force_only["first_force_satisfied"]["inc"] == 7
    cx_true = {(2, 7): {"topology_broken": True, "thresholds_broken": ["0.9"]}}
    lg_true = {(2, 7): {"ligament_ok": True}}
    sev = evaluate_severance(low_rows, cx_true, lg_true)
    assert sev["conjunctive_verdict"] == "SEVERED" and sev["first_severance"]["inc"] == 7
    # synthetic non-softening path: terminal force ratio stays above 5% -> NOT_SEVERED
    peak_rows = [(2, i + 1, 0.1 * (i + 1), 0.1 * (i + 1), 4.0 + 0.1 * i, 0.0) for i in range(4)]
    ns = evaluate_severance(peak_rows)
    assert ns["conjunctive_verdict"] == "NOT_SEVERED" and ns["severed"] is False
    partial = evaluate_severance(low_rows, cx_true, {})  # topology yes, ligament unknown
    assert partial["conjunctive_verdict"] == "UNDETERMINED_FORCE_ONLY"
    assert "ligament_ok" in partial["undetermined_reason"]

    # --- authentic read-only ABI check on the local frozen deck + UEL (if present)
    here = os.path.dirname(os.path.abspath(__file__))
    uel_path = os.path.join(here, "f42_mixed_uel.for")
    deck_path = os.path.join(here, "PK_C3_B45K_RIKS.inp")
    if os.path.isfile(uel_path) and os.path.isfile(deck_path):
        uel_text = open(uel_path, encoding="utf-8", errors="replace").read()
        deck_text = open(deck_path, encoding="utf-8", errors="replace").read()
        abi = authenticate_output_abi(deck_text, uel_text)
        assert abi["A1_uel_sha256_matches_frozen"], abi["failure_reasons"]
        assert abi["A2_sdv_requested_on_element_output"] and abi["A2_required_elset_has_sdv"]
        assert abi["A3_both_steps_request_element_sdv"], abi
        assert abi["authenticated"], abi["failure_reasons"]
    # --- ODB front-end refuses instead of guessing when no ODB exists
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        try:
            extract_odb_connectivity_v2(os.path.join(td, "absent.odb"), increment=1)
            raise AssertionError("absent ODB must raise NotImplementedError")
        except NotImplementedError as exc:
            assert "none available" in str(exc)
    return True


if __name__ == "__main__":
    import sys
    if "--self-check" in sys.argv[1:]:
        _self_check()
        print("extract_forward_solve_v2 self-check: PASS (synthetic fixtures; no ODB, no solve)")
    else:
        print(json.dumps({
            "extractor": "B45K_FORWARD_SOLVE_EXTRACT_V2",
            "uel_historical_ref_b": UEL_SHA_HISTORICAL_REF_B,
            "uel_current_full": UEL_SHA_CURRENT_FULL,
            "sdv_damage_index": SDV_DAMAGE_INDEX,
            "sdv_components_expected": SDV_COMPONENTS_EXPECTED,
            "default_registry": {k: (list(v) if isinstance(v, tuple) else v)
                                 for k, v in DEFAULT_REGISTRY.items()},
            "api": ["authenticate_output_abi", "authenticate_sdv_vector",
                    "parse_deck_output_requests", "detect_repeated_displacement",
                    "split_branches_v2", "branch_peaks", "matched_compare_v2",
                    "extract_crack_connectivity_v2", "extract_odb_connectivity_v2",
                    "AbaqusOdbBackend", "parse_inp_geometry", "element_centroids",
                    "corridor_width", "evaluate_ligament", "evaluate_severance"],
            "qualification_status": "OFFLINE_PREPARED_PENDING_SOLVE_DATA",
        }, indent=1))
