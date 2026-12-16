# -*- coding: utf-8 -*-
"""
shared_acceptance_gate_v2_resolved.py
=====================================
Resolved Method C Shared Acceptance Gate closing D1-F01..F10, Section 6
R01..R12, and independent review findings CBV2-BLOCK-01 through CBV2-BLOCK-05.

Registered thresholds (UNCHANGED):
  - DAMAGE_TOLERANCE          = 1.0e-7 (bounds and pointwise/continuum healing)
  - FORCE_CONTINUITY_MAX_PCT  = 5.0
  - ENERGY_CONTINUITY_MAX_PCT = 5.0
  - ENERGY_BALANCE_TOLERANCE  = 1.0e-7 kN*mm
"""
from __future__ import division, print_function

import hashlib
import json
import math
import os
import re

DAMAGE_TOLERANCE = 1.0e-7
FORCE_CONTINUITY_MAX_PCT = 5.0
ENERGY_CONTINUITY_MAX_PCT = 5.0
ENERGY_BALANCE_TOLERANCE = 1.0e-7
DONOR_RF2_FLOOR_KN = 1.0e-6
HOLD_U2_ERR_MAX_MM = 1.0e-6
PHASE_STATIONARITY_MAX = 1.0e-6
MECH_RESIDUAL_MAX = 1.0e-7
MPC_KINEMATIC_MAX = 1.0e-12
HISTORY_DELTA_TOL = -1.0e-12

GATE_SPEC_ID = "METHOD_C_SHARED_ACCEPTANCE_GATE_V2_RESOLVED"
ALLOWED_SCHEMAS = (
    "METHOD_C_ACCEPTANCE_EVIDENCE_V2_AUTH",
    "METHOD_C_ACCEPTANCE_EVIDENCE_V2_RESOLVED",
)
REQUIRED_SECTIONS = (
    "identity",
    "damage_field",
    "continuum_certification",
    "history_provenance",
    "force",
    "energy",
)
SECTION6_SECTIONS = (
    "history_transfer",
    "equilibrium",
    "restart_and_rollback",
    "causal_refinement",
    "fracture_connectivity",
)
IDENTITY_REQUIRED_KEYS = (
    "case_id",
    "cycle_id",
    "donor_mesh_sha256",
    "receiver_mesh_sha256",
    "donor_field_sha256",
    "source_sha256",
    "uel_sha256",
    "step",
    "increment",
)
ALLOWED_CONNECTIVITY_METHODS = (
    "EXACT_NODAL_GRAPH_CONNECTED",
    "DAMAGE_PATH_COMPONENT_GRAPH",
    "BOUNDARY_TO_BOUNDARY_SEVERANCE_GRAPH",
    "topological_perimeter_graph",
    "ligament_graph",
)
ALLOWED_OPERATION_SCOPES = ("INTERMEDIATE_TRANSITION", "COMPLETE_FRACTURE")
FIVEHOLE_DECK_SHA256 = "B4F87114A2200EB5DA0A3BC31872AAE9E664E2402DDA84B773C296FDD2BD0455"
SEVENHOLE_REQUIRED_EDGES = (
    "left_edge-h1",
    "h1-h2",
    "h1-h3",
    "h2-h4",
    "h3-h4",
    "h3-h5",
    "h4-h6",
    "h5-h6",
    "h5-h7",
    "h6-h7",
    "h7-right_edge",
)
_HEX64 = re.compile(r"^[0-9A-Fa-f]{64}$")


def _is_finite_number(v):
    return (isinstance(v, (int, float)) and not isinstance(v, bool)
            and math.isfinite(float(v)))


def _is_strict_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _valid_hash(v):
    if not isinstance(v, str) or not _HEX64.match(v):
        return False
    return len(set(v.upper())) > 1


def compute_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            blk = fh.read(65536)
            if not blk:
                break
            h.update(blk)
    return h.hexdigest().upper()


def _issue(issues, category, message, section=None):
    item = {"category": category, "message": message}
    if section is not None:
        item["section"] = section
    issues.append(item)


def _authenticate_hash(issues, claimed, artifact_path, label, section):
    if not _valid_hash(claimed):
        _issue(issues, "MISSING_EVIDENCE",
               "%s missing, malformed or placeholder" % label, section)
        return None
    if not artifact_path or not isinstance(artifact_path, str):
        _issue(issues, "UNAUTHENTICATED_EVIDENCE",
               "%s has no referenced artifact_path for hash verification" % label,
               section)
        return None
    if not os.path.isfile(artifact_path):
        _issue(issues, "UNAUTHENTICATED_EVIDENCE",
               "%s artifact does not exist: %s" % (label, artifact_path), section)
        return None
    actual = compute_sha256(artifact_path)
    if actual != claimed.upper():
        _issue(issues, "EVIDENCE_HASH_MISMATCH",
               "%s sha256 mismatch: claimed=%s actual=%s"
               % (label, claimed.upper(), actual), section)
        return None
    return artifact_path


def _load_required_json_artifact(issues, claimed, artifact_path, section, label):
    """Authenticate file hash AND require non-empty valid JSON object payload."""
    ap = _authenticate_hash(issues, claimed, artifact_path, "%s_sha256" % label, section)
    if ap is None:
        return None
    if not str(ap).lower().endswith(".json"):
        _issue(issues, "UNAUTHENTICATED_EVIDENCE",
               "%s requires typed .json artifact, got %s" % (label, ap), section)
        return None
    try:
        with open(ap, "r", encoding="utf-8") as fh:
            obj = json.load(fh)
        if not isinstance(obj, dict) or not obj:
            _issue(issues, "PAYLOAD_MISMATCH",
                   "%s JSON artifact is empty or not an object" % label, section)
            return None
        return obj
    except Exception as exc:
        _issue(issues, "PAYLOAD_MISMATCH",
               "%s JSON artifact unreadable: %r" % (label, exc), section)
        return None


ALLOWED_LIGAMENT_STATES = ("INTACT", "PARTIAL", "SEVERED")


def _require_json_field(issues, payload, key, expected_val, section, label, tol=1e-12):
    if payload is None:
        return
    if key not in payload:
        _issue(issues, "PAYLOAD_MISMATCH",
               "%s missing required JSON payload key '%s'" % (label, key), section)
        return
    pv = payload[key]
    if isinstance(pv, bool) != isinstance(expected_val, bool):
        _issue(issues, "PAYLOAD_MISMATCH",
               "%s.%s type mismatch: claimed=%r (%s) vs payload=%r (%s)"
               % (label, key, expected_val, type(expected_val).__name__, pv, type(pv).__name__),
               section)
        return
    if _is_finite_number(pv) and _is_finite_number(expected_val):
        if abs(float(pv) - float(expected_val)) > tol:
            _issue(issues, "PAYLOAD_MISMATCH",
                   "%s.%s claimed=%r != artifact payload=%r"
                   % (label, key, expected_val, pv), section)
    elif pv != expected_val:
        _issue(issues, "PAYLOAD_MISMATCH",
               "%s.%s claimed=%r != artifact payload=%r"
               % (label, key, expected_val, pv), section)


def _check_payload_provenance(issues, payload, ident, section, label):
    """G0-R01: Mandatory typed provenance check on every authenticated JSON payload."""
    if payload is None or not isinstance(ident, dict):
        return
    for k in ("case_id", "cycle_id"):
        val = payload.get(k)
        exp = ident.get(k)
        if not isinstance(val, str) or not val.strip():
            _issue(issues, "IDENTITY_MISMATCH",
                   "%s missing required string provenance '%s'" % (label, k), section)
        elif val != exp:
            _issue(issues, "IDENTITY_MISMATCH",
                   "%s.%s=%r disagrees with identity=%r" % (label, k, val, exp), section)
    for k in ("step", "increment"):
        val = payload.get(k)
        exp = ident.get(k)
        if not _is_strict_int(val):
            _issue(issues, "IDENTITY_MISMATCH",
                   "%s missing required strict integer provenance '%s'" % (label, k), section)
        elif not _is_strict_int(exp) or val != exp:
            _issue(issues, "IDENTITY_MISMATCH",
                   "%s.%s=%r disagrees with identity=%r" % (label, k, val, exp), section)
    for hkey in ("donor_mesh_sha256", "receiver_mesh_sha256"):
        val = payload.get(hkey)
        exp = ident.get(hkey)
        if not _valid_hash(val):
            _issue(issues, "IDENTITY_MISMATCH",
                   "%s missing/malformed provenance '%s'" % (label, hkey), section)
        elif not _valid_hash(exp) or str(val).upper() != str(exp).upper():
            _issue(issues, "IDENTITY_MISMATCH",
                   "%s.%s disagrees with identity" % (label, hkey), section)


def _reconstruct_physical_mesh_and_mpcs(mesh_path):
    """G0-R09: Independently reconstruct physical U1/Q4 + U3/T3 GP inventory, geometric T-junctions,
    expected hanging-node MPCs, and actual *EQUATION / JSON equation matches from raw mesh topology.
    Rejects summary-only metadata (expected_pair_ids / n_quads / n_tris without connectivity).
    """
    info = {
        "known": False,
        "error": None,
        "gp_count": 0,
        "expected_pair_ids": [],
        "has_hanging_nodes": False,
        "hanging_equation_count": 0,
        "expected_equations": set(),
        "actual_equations": set(),
        "mpc_errors": [],
        "n_holes": None,
    }
    if not mesh_path or not isinstance(mesh_path, str) or not os.path.isfile(mesh_path):
        info["error"] = "missing receiver_mesh_artifact_path"
        return info

    nodes = {}
    quads = {}
    tris = {}
    top_nids = set()
    bot_nids = set()
    rp_nids = set()
    parsed_eq_triplets = []
    bad_eq_msgs = []
    low = mesh_path.lower()

    if low.endswith(".json"):
        try:
            with open(mesh_path, "r", encoding="utf-8") as fh:
                m = json.load(fh)
            if not isinstance(m, dict) or not isinstance(m.get("nodes"), dict):
                info["error"] = "mesh JSON must contain physical nodes dictionary (summary-only disallowed)"
                return info
            has_q = isinstance(m.get("quads"), dict)
            has_t = isinstance(m.get("tris"), dict)
            if not (has_q or has_t):
                info["error"] = "mesh JSON must contain physical quads and/or tris connectivity"
                return info
            for k, xy in m["nodes"].items():
                if not isinstance(xy, (list, tuple)) or len(xy) != 2 or not (_is_finite_number(xy[0]) and _is_finite_number(xy[1])):
                    info["error"] = "non-finite physical node coordinate at node %s: %r" % (k, xy)
                    return info
                nodes[int(k)] = (float(xy[0]), float(xy[1]))
            for k, c in (m.get("quads") or {}).items():
                if len(c) != 4:
                    info["error"] = "quad element %s does not have 4 nodes" % k
                    return info
                quads[int(k)] = [int(x) for x in c]
            for k, c in (m.get("tris") or {}).items():
                if len(c) != 3:
                    info["error"] = "tri element %s does not have 3 nodes" % k
                    return info
                tris[int(k)] = [int(x) for x in c]
            if isinstance(m.get("nsets"), dict):
                top_nids = set(int(x) for x in (m["nsets"].get("N_TOP") or []))
                bot_nids = set(int(x) for x in (m["nsets"].get("N_BOTTOM") or []))
                rp_nids = set(int(x) for x in (m["nsets"].get("N_RP") or []))
            if "equations" in m:
                if not isinstance(m["equations"], list):
                    bad_eq_msgs.append("mesh JSON equations must be a list")
                else:
                    for item in m["equations"]:
                        if isinstance(item, dict):
                            try:
                                mid = int(item["mid"])
                                a = int(item["a"])
                                b = int(item["b"])
                                dof = int(item["dof"])
                                wm = float(item.get("w_mid", 1.0))
                                wa = float(item.get("w_a", -0.5))
                                wb = float(item.get("w_b", -0.5))
                                parsed_eq_triplets.append((mid, dof, wm, a, dof, wa, b, dof, wb))
                            except Exception as exc:
                                bad_eq_msgs.append("malformed JSON equation %r: %r" % (item, exc))
                        elif isinstance(item, (list, tuple)) and len(item) >= 4:
                            mid, a, b, dof = int(item[0]), int(item[1]), int(item[2]), int(item[3])
                            wm = float(item[4]) if len(item) > 4 else 1.0
                            wa = float(item[5]) if len(item) > 5 else -0.5
                            wb = float(item[6]) if len(item) > 6 else -0.5
                            parsed_eq_triplets.append((mid, dof, wm, a, dof, wa, b, dof, wb))
                        else:
                            bad_eq_msgs.append("malformed JSON equation entry %r" % (item,))
            if _is_strict_int(m.get("n_holes")):
                info["n_holes"] = int(m["n_holes"])
        except Exception as exc:
            info["error"] = "mesh JSON parse failed: %r" % (exc,)
            return info
    elif low.endswith(".inp"):
        try:
            with open(mesh_path, "r", encoding="utf-8", errors="replace") as fh:
                lines = fh.readlines()
            sec = None
            cur_el = None
            cur_nset = None
            eq_state = None
            for raw in lines:
                s = raw.strip()
                if not s or s.startswith("**"):
                    continue
                if s.startswith("*"):
                    up = s.upper()
                    sec = None
                    cur_el = None
                    cur_nset = None
                    eq_state = None
                    if up.startswith("*NODE") and "OUTPUT" not in up and "PRINT" not in up:
                        sec = "NODE"
                    elif up.startswith("*ELEMENT") and "OUTPUT" not in up:
                        if "TYPE=U1" in up:
                            sec, cur_el = "ELEM", "Q4"
                        elif "TYPE=U3" in up:
                            sec, cur_el = "ELEM", "T3"
                    elif up.startswith("*NSET"):
                        m_ns = re.search(r"NSET\s*=\s*([A-Za-z0-9_]+)", up)
                        if m_ns and m_ns.group(1) in ("N_TOP", "N_BOTTOM", "N_RP"):
                            sec, cur_nset = "NSET", m_ns.group(1)
                    elif up.startswith("*EQUATION"):
                        sec, eq_state = "EQ", {"nterms": None, "tokens": []}
                    continue
                if sec == "NODE":
                    parts = [p.strip() for p in s.split(",") if p.strip()]
                    if len(parts) >= 3:
                        x_v, y_v = float(parts[1]), float(parts[2])
                        if not (math.isfinite(x_v) and math.isfinite(y_v)):
                            info["error"] = "non-finite INP node coordinate at node %s" % parts[0]
                            return info
                        nodes[int(parts[0])] = (x_v, y_v)
                elif sec == "ELEM":
                    parts = [int(p.strip()) for p in s.split(",") if p.strip()]
                    if cur_el == "Q4" and len(parts) == 5:
                        quads[parts[0]] = parts[1:]
                    elif cur_el == "T3" and len(parts) == 4:
                        tris[parts[0]] = parts[1:]
                elif sec == "NSET":
                    for p in s.split(","):
                        ps = p.strip()
                        if ps and ps.lstrip("-").isdigit():
                            if cur_nset == "N_TOP":
                                top_nids.add(int(ps))
                            elif cur_nset == "N_BOTTOM":
                                bot_nids.add(int(ps))
                            elif cur_nset == "N_RP":
                                rp_nids.add(int(ps))
                elif sec == "EQ" and eq_state is not None:
                    parts = [p.strip() for p in s.split(",") if p.strip()]
                    if eq_state["nterms"] is None:
                        eq_state["nterms"] = int(parts[0])
                    else:
                        eq_state["tokens"].extend(parts)
                        if len(eq_state["tokens"]) >= 3 * eq_state["nterms"]:
                            nt = eq_state["nterms"]
                            toks = eq_state["tokens"]
                            if nt == 2:
                                n0, n1 = int(toks[0]), int(toks[3])
                                if (n0 in rp_nids) or (n1 in rp_nids) or (999999 in (n0, n1)):
                                    pass  # Rigid bar tie to RP node (excluded from hanging-node MPCs)
                                else:
                                    bad_eq_msgs.append("unexpected 2-term non-RP equation %r" % (toks,))
                            elif nt == 3:
                                parsed_eq_triplets.append((
                                    int(toks[0]), int(toks[1]), float(toks[2]),
                                    int(toks[3]), int(toks[4]), float(toks[5]),
                                    int(toks[6]), int(toks[7]), float(toks[8]),
                                ))
                            else:
                                bad_eq_msgs.append("unsupported %d-term physical equation" % nt)
        except Exception as exc:
            info["error"] = "mesh INP parse failed: %r" % (exc,)
            return info
    else:
        info["error"] = "unsupported receiver_mesh_artifact_path extension (require physical .inp or .json mesh)"
        return info

    all_e = dict(quads)
    all_e.update(tris)
    if not all_e or not nodes:
        info["error"] = "receiver mesh contains no physical U1/Q4 or U3/T3 elements or nodes"
        return info

    # Exclude RP / unreferenced nodes explicitly
    elem_verts = set()
    for eid, conn in all_e.items():
        for n in conn:
            if n not in nodes:
                info["error"] = "element %s references missing node %s" % (eid, n)
                return info
            elem_verts.add(n)

    if not top_nids and elem_verts:
        max_y = max(nodes[n][1] for n in elem_verts)
        top_nids = {n for n in elem_verts if abs(nodes[n][1] - max_y) <= 1e-7}
    if not bot_nids and elem_verts:
        min_y = min(nodes[n][1] for n in elem_verts)
        bot_nids = {n for n in elem_verts if abs(nodes[n][1] - min_y) <= 1e-7}

    # Exact material-point IDs reconstructed from physical elements + registered Gauss rule
    exp_ids = ["e%d_gp%d" % (eid, k) for eid in sorted(quads) for k in range(1, 5)]
    exp_ids.extend("e%d_gp1" % eid for eid in sorted(tris))
    info["expected_pair_ids"] = exp_ids
    info["gp_count"] = len(exp_ids)

    # Geometric T-junction detection on physical edges (excluding RP/unreferenced nodes)
    edge_to_elems = {}
    for eid, conn in all_e.items():
        nv = len(conn)
        for i in range(nv):
            a, b = conn[i], conn[(i + 1) % nv]
            ek = (a, b) if a < b else (b, a)
            edge_to_elems.setdefault(ek, []).append(eid)

    expected_eqs = set()
    for (ea, eb), inc in sorted(edge_to_elems.items()):
        if len(inc) != 1:
            continue
        x1, y1 = nodes[ea]
        x2, y2 = nodes[eb]
        dx, dy = x2 - x1, y2 - y1
        l2 = dx * dx + dy * dy
        if l2 <= 0.0:
            bad_eq_msgs.append("zero-length edge (%d, %d)" % (ea, eb))
            continue
        seg_l = math.sqrt(l2)
        minx, maxx = (x1, x2) if x1 < x2 else (x2, x1)
        miny, maxy = (y1, y2) if y1 < y2 else (y2, y1)
        pad = 1e-7 * max(1.0, seg_l)
        for mid in sorted(elem_verts):
            if mid == ea or mid == eb:
                continue
            px, py = nodes[mid]
            if px < minx - pad or px > maxx + pad or py < miny - pad or py > maxy + pad:
                continue
            cross = abs(dx * (py - y1) - dy * (px - x1))
            if cross <= 1e-9 * seg_l:
                t = ((px - x1) * dx + (py - y1) * dy) / l2
                if 1e-4 < t < 1.0 - 1e-4:
                    if abs(t - 0.5) > 1e-4:
                        bad_eq_msgs.append("non-2:1 T-junction midpoint node %d at t=%.6g on (%d, %d)" % (mid, t, ea, eb))
                    if mid in top_nids and ea in top_nids and eb in top_nids:
                        dofs = (3,)
                    elif mid in bot_nids and ea in bot_nids and eb in bot_nids:
                        dofs = (1, 3)
                    else:
                        dofs = (1, 2, 3)
                    for d in dofs:
                        expected_eqs.add((mid, ea, eb, d))

    actual_eqs = set()
    seen_eq_keys = set()
    for (mid, dm, wm, a, da, wa, b, db, wb) in parsed_eq_triplets:
        if not (math.isfinite(wm) and math.isfinite(wa) and math.isfinite(wb)):
            bad_eq_msgs.append("G0-R09A: non-finite hanging equation weights for node %r: (%r, %r, %r)" % (mid, wm, wa, wb))
            continue
        if dm != da or dm != db or dm not in (1, 2, 3):
            bad_eq_msgs.append("equation DOF mismatch (%d: %d,%d,%d)" % (mid, dm, da, db))
            continue
        if (mid, dm) in seen_eq_keys:
            bad_eq_msgs.append("duplicate hanging equation for node %d dof %d" % (mid, dm))
            continue
        seen_eq_keys.add((mid, dm))
        if abs(wm) < 1e-12 or abs((wa / wm) + 0.5) > 1e-9 or abs((wb / wm) + 0.5) > 1e-9:
            bad_eq_msgs.append("wrong hanging equation weights for node %d dof %d: (%.6g, %.6g, %.6g)" % (mid, dm, wm, wa, wb))
            continue
        ea, eb = (a, b) if a < b else (b, a)
        actual_eqs.add((mid, ea, eb, dm))

    if expected_eqs != actual_eqs:
        missing_eq = sorted(expected_eqs - actual_eqs)
        extra_eq = sorted(actual_eqs - expected_eqs)
        bad_eq_msgs.append("MPC inventory mismatch (missing=%r, extra=%r)" % (missing_eq[:6], extra_eq[:6]))

    info["expected_equations"] = expected_eqs
    info["actual_equations"] = actual_eqs
    info["hanging_equation_count"] = len(expected_eqs)
    info["has_hanging_nodes"] = (len(expected_eqs) > 0)
    info["mpc_errors"] = bad_eq_msgs
    info["known"] = True
    return info


def _check_nonneg_residual(issues, eq, key, max_tol, checks_name="equilibrium"):
    val = eq.get(key)
    if not _is_finite_number(val) or float(val) < 0.0 or float(val) > max_tol:
        _issue(issues, "EQUILIBRIUM_GATE_FAIL",
               "equilibrium.%s=%r invalid (must be finite in [0, %.3e])" % (key, val, max_tol),
               checks_name)
        return False
    return True


def evaluate_shared_acceptance_gate_v2_resolved(
    record,
    require_section6=True,
    require_raw_energy=True,
    require_identity_artifacts=True,
):
    """Fail-closed evaluation across D1 authentication + CBV2-BLOCK-01..05 + Section 6."""
    issues = []
    checks = {}
    if not isinstance(record, dict):
        _issue(issues, "MISSING_EVIDENCE", "acceptance record must be a dict")
        return _result(issues, checks)

    schema = record.get("schema")
    if schema not in ALLOWED_SCHEMAS:
        _issue(issues, "MISSING_EVIDENCE",
               "schema %r not in allowed %r" % (schema, ALLOWED_SCHEMAS))

    for section in REQUIRED_SECTIONS:
        if section not in record or record[section] is None:
            _issue(issues, "MISSING_EVIDENCE",
                   "required section missing: %s" % section, section)
    if require_section6:
        for section in SECTION6_SECTIONS:
            if section not in record or record[section] is None:
                _issue(issues, "MISSING_EVIDENCE",
                       "required Section 6 section missing: %s" % section, section)
    if issues:
        return _result(issues, checks)

    # ---- identity binding + disk artifact rehashing ----------------------
    ident = record["identity"]
    if not isinstance(ident, dict):
        _issue(issues, "MISSING_EVIDENCE", "identity must be a dict", "identity")
        return _result(issues, checks)
    for key in IDENTITY_REQUIRED_KEYS:
        v = ident.get(key)
        if v is None or (isinstance(v, str) and not v.strip()):
            _issue(issues, "MISSING_EVIDENCE", "identity.%s missing" % key, "identity")
    for hkey, akey in (
        ("donor_mesh_sha256", "donor_mesh_artifact_path"),
        ("receiver_mesh_sha256", "receiver_mesh_artifact_path"),
        ("source_sha256", "source_artifact_path"),
        ("uel_sha256", "uel_artifact_path"),
    ):
        if require_identity_artifacts or ident.get(akey) is not None:
            _authenticate_hash(issues, ident.get(hkey), ident.get(akey),
                               "identity.%s" % hkey, "identity")
        elif not _valid_hash(ident.get(hkey)):
            _issue(issues, "MISSING_EVIDENCE",
                   "identity.%s malformed/placeholder" % hkey, "identity")
    if not _valid_hash(ident.get("donor_field_sha256")):
        _issue(issues, "MISSING_EVIDENCE",
               "identity.donor_field_sha256 malformed/placeholder", "identity")
    df = record.get("damage_field")
    if isinstance(df, dict) and ident.get("donor_field_sha256") and df.get("donor_field_sha256"):
        if str(ident["donor_field_sha256"]).upper() != str(df["donor_field_sha256"]).upper():
            _issue(issues, "IDENTITY_MISMATCH",
                   "identity.donor_field_sha256 disagrees with damage_field.donor_field_sha256",
                   "identity")
    checks["identity"] = {k: ident.get(k) for k in ("case_id", "cycle_id", "step", "increment")}

    # ---- R01 & R02: damage bounds + complete material-point inventory ------
    if not isinstance(df, dict):
        _issue(issues, "MISSING_EVIDENCE", "damage_field must be a dict", "damage_field")
    else:
        df_payload = _load_required_json_artifact(
            issues, df.get("field_sha256"), df.get("field_artifact_path"),
            "damage_field", "damage_field.field"
        )
        _check_payload_provenance(issues, df_payload, ident, "damage_field", "damage_field")
        _authenticate_hash(issues, df.get("donor_field_sha256"),
                           df.get("donor_field_artifact_path"),
                           "damage_field.donor_field_sha256", "damage_field")

        gm = df.get("global_max")
        if gm is not None and not isinstance(gm, dict):
            _issue(issues, "MISSING_EVIDENCE",
                   "damage_field.global_max must be a dict when supplied", "damage_field")

        bounds = df.get("bounds")
        if not isinstance(bounds, dict) or not _is_finite_number(bounds.get("d_min")) \
                or not _is_finite_number(bounds.get("d_max")):
            _issue(issues, "MISSING_EVIDENCE",
                   "damage_field.bounds d_min/d_max missing or non-finite", "damage_field")
        else:
            dmin, dmax = float(bounds["d_min"]), float(bounds["d_max"])
            if dmin > dmax:
                _issue(issues, "DAMAGE_BOUND_VIOLATION",
                       "inverted damage bounds d_min=%.12g > d_max=%.12g" % (dmin, dmax),
                       "damage_field")
            _require_json_field(issues, df_payload, "d_min", dmin, "damage_field", "damage_field")
            _require_json_field(issues, df_payload, "d_max", dmax, "damage_field", "damage_field")
            bvio = max(-dmin, dmax - 1.0)
            checks["damage_bounds"] = {"d_min": dmin, "d_max": dmax, "bound_violation": bvio, "tolerance": DAMAGE_TOLERANCE}
            if not math.isfinite(bvio) or bvio > DAMAGE_TOLERANCE:
                _issue(issues, "DAMAGE_BOUND_VIOLATION",
                       "damage bounds violated: d_min=%.12g d_max=%.12g violation=%.3e > %.3e"
                       % (dmin, dmax, bvio, DAMAGE_TOLERANCE), "damage_field")

        # CBV2-BLOCK-05 / G0-R02: mandatory non-negative finite irreversibility budget
        budget = df.get("irreversibility_budget")
        bkeys = ("projection", "enforcement", "serialization", "evaluation")
        if not isinstance(budget, dict) or not all(_is_finite_number(budget.get(k)) for k in bkeys):
            _issue(issues, "MISSING_EVIDENCE", "damage_field.irreversibility_budget is mandatory and must include all 4 numeric terms", "damage_field")
        elif any(float(budget[k]) < 0.0 for k in bkeys):
            _issue(issues, "IRREVERSIBILITY_BUDGET_INVALID",
                   "irreversibility_budget terms must be non-negative: %r" % (budget,), "damage_field")
        else:
            btot = sum(float(budget[k]) for k in bkeys)
            if df_payload is not None:
                p_bud = df_payload.get("irreversibility_budget")
                if not isinstance(p_bud, dict):
                    _issue(issues, "PAYLOAD_MISMATCH", "damage_field payload missing irreversibility_budget", "damage_field")
                else:
                    for bk in bkeys:
                        _require_json_field(issues, p_bud, bk, float(budget[bk]), "damage_field", "damage_field.irreversibility_budget")
            if btot > DAMAGE_TOLERANCE + 1e-16:
                _issue(issues, "IRREVERSIBILITY_BUDGET_EXCEEDED",
                       "combined error budget %.3e > %.3e" % (btot, DAMAGE_TOLERANCE), "damage_field")

        # CBV2-BLOCK-03 / G0-R02 / G0-R09: independently reconstructed physical element-GP inventory
        pw = df.get("pointwise")
        mesh_meta = _reconstruct_physical_mesh_and_mpcs(ident.get("receiver_mesh_artifact_path"))
        if not isinstance(pw, dict):
            _issue(issues, "MISSING_EVIDENCE", "damage_field.pointwise missing", "damage_field")
        else:
            pairs = pw.get("pairs")
            cov = pw.get("coverage_fraction")
            min_dd = pw.get("min_delta_d")
            n_expected = pw.get("n_pairs")
            exp_mesh_pairs = pw.get("expected_mesh_pair_count")

            if not isinstance(pairs, list) or not pairs:
                _issue(issues, "MISSING_EVIDENCE", "pointwise per-pair evidence missing", "damage_field")
            if not _is_finite_number(cov) or float(cov) != 1.0:
                _issue(issues, "MISSING_EVIDENCE", "pointwise coverage_fraction must be 1.0", "damage_field")
            if not _is_strict_int(exp_mesh_pairs) or exp_mesh_pairs <= 0:
                _issue(issues, "MISSING_EVIDENCE",
                       "pointwise.expected_mesh_pair_count is mandatory positive int", "damage_field")
            if not _is_strict_int(n_expected) or n_expected != len(pairs or []) \
                    or (_is_strict_int(exp_mesh_pairs) and len(pairs or []) != exp_mesh_pairs):
                _issue(issues, "POINTWISE_SUMMARY_MISMATCH",
                       "pointwise pairs=%d n_pairs=%r expected_mesh_pair_count=%r mismatch"
                       % (len(pairs or []), n_expected, exp_mesh_pairs), "damage_field")

            if not mesh_meta["known"]:
                _issue(issues, "UNAUTHENTICATED_EVIDENCE",
                       "G0-R09: cannot reconstruct physical GP inventory from receiver_mesh_artifact_path (%s)"
                       % (mesh_meta.get("error"),), "damage_field")
            elif _is_strict_int(exp_mesh_pairs) and mesh_meta["gp_count"] != exp_mesh_pairs:
                _issue(issues, "POINTWISE_INVENTORY_MISMATCH",
                       "G0-R09: physical mesh GP count=%d disagrees with claimed expected_mesh_pair_count=%d"
                       % (mesh_meta["gp_count"], exp_mesh_pairs), "damage_field")

            recomputed = []
            seen_ids = set()
            if isinstance(pairs, list) and pairs:
                bad_pair = False
                for p in pairs:
                    if not isinstance(p, dict) or not _is_finite_number(p.get("donor")) \
                            or not _is_finite_number(p.get("receiver")):
                        bad_pair = True
                        break
                    pid = p.get("id") if "id" in p else p.get("gp_id")
                    if not isinstance(pid, str) or not pid.strip():
                        _issue(issues, "MISSING_EVIDENCE",
                               "pointwise pair missing explicit material-point string id", "damage_field")
                        bad_pair = True
                        break
                    if pid in seen_ids:
                        _issue(issues, "DUPLICATE_PAIR_ID",
                               "duplicate pointwise pair id=%r" % (pid,), "damage_field")
                        bad_pair = True
                        break
                    seen_ids.add(pid)
                    recomputed.append(float(p["receiver"]) - float(p["donor"]))

                exp_ids = pw.get("expected_pair_ids")
                if not isinstance(exp_ids, list) or not exp_ids or len(exp_ids) != len(set(exp_ids)) \
                        or not all(isinstance(x, str) and x.strip() for x in exp_ids):
                    _issue(issues, "MISSING_EVIDENCE",
                           "pointwise.expected_pair_ids is mandatory list of unique string IDs", "damage_field")
                elif not bad_pair:
                    exp_set = set(exp_ids)
                    missing_ids = exp_set - seen_ids
                    extra_ids = seen_ids - exp_set
                    if missing_ids or extra_ids:
                        _issue(issues, "POINTWISE_INVENTORY_MISMATCH",
                               "pair inventory mismatch: missing=%d extra=%d"
                               % (len(missing_ids), len(extra_ids)), "damage_field")
                    if mesh_meta["known"]:
                        mesh_id_set = set(mesh_meta["expected_pair_ids"])
                        if seen_ids != mesh_id_set or exp_set != mesh_id_set:
                            _issue(issues, "POINTWISE_INVENTORY_MISMATCH",
                                   "G0-R09: pair identities disagree with physical U1/Q4+U3/T3 mesh inventory",
                                   "damage_field")

                if bad_pair:
                    if not any(i["category"] in ("MISSING_EVIDENCE", "DUPLICATE_PAIR_ID") and i.get("section") == "damage_field" for i in issues):
                        _issue(issues, "MISSING_EVIDENCE", "pointwise pair entry malformed", "damage_field")
                elif len(recomputed) == len(pairs):
                    rec_min = min(recomputed)
                    if not _is_finite_number(min_dd):
                        _issue(issues, "MISSING_EVIDENCE", "pointwise min_delta_d missing", "damage_field")
                    elif abs(float(min_dd) - rec_min) > 1e-12:
                        _issue(issues, "POINTWISE_SUMMARY_MISMATCH",
                               "claimed min_delta_d=%.12g != recomputed %.12g" % (float(min_dd), rec_min), "damage_field")
                    _require_json_field(issues, df_payload, "min_delta_d", rec_min, "damage_field", "damage_field")
                    checks["pointwise_irreversibility"] = {
                        "min_delta_d": rec_min, "tolerance": DAMAGE_TOLERANCE, "n_pairs": len(pairs),
                    }
                    if rec_min < -DAMAGE_TOLERANCE:
                        _issue(issues, "LOCAL_HEALING_DETECTED",
                               "pointwise local healing detected: min_delta_d=%.12g < -%.3e"
                               % (rec_min, DAMAGE_TOLERANCE), "damage_field")

    # ---- R03: continuum cross-mesh certification --------------------------
    cc = record["continuum_certification"]
    if not isinstance(cc, dict):
        _issue(issues, "MISSING_EVIDENCE", "continuum_certification must be a dict", "continuum_certification")
    else:
        cc_payload = _load_required_json_artifact(
            issues, cc.get("certifier_sha256"), cc.get("certifier_artifact_path"),
            "continuum_certification", "continuum.certifier"
        )
        _check_payload_provenance(issues, cc_payload, ident, "continuum_certification", "continuum")
        status = cc.get("status")
        cert_frac = cc.get("certified_area_fraction")
        unr_area = cc.get("unresolved_area_mm2")
        fail_area = cc.get("failed_area_mm2")
        unr_pairs = cc.get("unresolved_pair_count")
        if status is None or cert_frac is None or unr_area is None \
                or fail_area is None or not _is_strict_int(unr_pairs):
            _issue(issues, "MISSING_EVIDENCE",
                   "continuum certification fields incomplete/non-int", "continuum_certification")
        else:
            _require_json_field(issues, cc_payload, "certified_area_fraction", cert_frac, "continuum_certification", "continuum")
            _require_json_field(issues, cc_payload, "unresolved_area_mm2", unr_area, "continuum_certification", "continuum")
            _require_json_field(issues, cc_payload, "failed_area_mm2", fail_area, "continuum_certification", "continuum")
            _require_json_field(issues, cc_payload, "unresolved_pair_count", unr_pairs, "continuum_certification", "continuum")
            bad = (status != "CERTIFIED"
                   or not _is_finite_number(cert_frac) or float(cert_frac) != 1.0
                   or not _is_finite_number(unr_area) or float(unr_area) != 0.0
                   or not _is_finite_number(fail_area) or float(fail_area) != 0.0
                   or unr_pairs != 0)
            checks["continuum_certification"] = {
                "status": status, "certified_area_fraction": cert_frac,
                "unresolved_area_mm2": unr_area, "failed_area_mm2": fail_area,
                "unresolved_pair_count": unr_pairs,
            }
            if bad:
                _issue(issues, "UNRESOLVED_CONTINUUM_CERTIFICATION",
                       "continuum certification incomplete: status=%r cert=%r unr=%r fail=%r unr_pairs=%r"
                       % (status, cert_frac, unr_area, fail_area, unr_pairs), "continuum_certification")

    # ---- R08: committed history provenance --------------------------------
    hp = record["history_provenance"]
    if not isinstance(hp, dict):
        _issue(issues, "MISSING_EVIDENCE", "history_provenance must be a dict", "history_provenance")
    else:
        _authenticate_hash(issues, hp.get("committed_checkpoint_sha256"),
                           hp.get("committed_checkpoint_artifact_path"),
                           "history_provenance.committed_checkpoint_sha256",
                           "history_provenance")
        hp_payload = _load_required_json_artifact(
            issues, hp.get("provenance_evidence_sha256"), hp.get("provenance_evidence_artifact_path"),
            "history_provenance", "history_provenance.provenance_evidence"
        )
        _check_payload_provenance(issues, hp_payload, ident, "history_provenance", "history_provenance")
        _require_json_field(issues, hp_payload, "classification", hp.get("classification"),
                            "history_provenance", "history_provenance")
        ok = (hp.get("classification") == "AUTHENTIC_COMMITTED"
              and hp.get("trial_proxy") is False
              and hp.get("native_restart_verified") is True)
        checks["history_provenance"] = {
            "classification": hp.get("classification"),
            "trial_proxy": hp.get("trial_proxy"),
            "native_restart_verified": hp.get("native_restart_verified"),
        }
        if not ok:
            _issue(issues, "UNAUTHENTICATED_COMMITTED_HISTORY",
                   "committed history provenance not authenticated", "history_provenance")

    # ---- CBV2-BLOCK-02/05: Force continuity + authenticated reaction + hold u2
    force = record["force"]
    fc_sec = record.get("fracture_connectivity")
    if not isinstance(force, dict):
        _issue(issues, "MISSING_EVIDENCE", "force must be a dict", "force")
    else:
        f_payload = _load_required_json_artifact(
            issues, force.get("reaction_history_sha256"), force.get("reaction_history_artifact_path"),
            "force", "force.reaction_history"
        )
        _check_payload_provenance(issues, f_payload, ident, "force", "force")
        donor = force.get("donor_rf2_kN")
        recv = force.get("receiver_step1_rf2_kN")
        delta = force.get("delta_pct")
        f_mode = force.get("force_mode", "HOLD_TRANSITION")
        if f_mode not in ("HOLD_TRANSITION", "NEAR_ZERO_COMPLETE_FRACTURE_TERMINAL"):
            _issue(issues, "MISSING_EVIDENCE", "force.force_mode=%r invalid" % (f_mode,), "force")

        if not _is_finite_number(donor) or not _is_finite_number(recv) or not _is_finite_number(delta):
            _issue(issues, "MISSING_EVIDENCE", "force donor/receiver/delta missing/non-finite", "force")
        else:
            donor, recv, delta = float(donor), float(recv), float(delta)
            _require_json_field(issues, f_payload, "donor_rf2_kN", donor, "force", "force")
            _require_json_field(issues, f_payload, "receiver_step1_rf2_kN", recv, "force", "force")
            if f_mode == "NEAR_ZERO_COMPLETE_FRACTURE_TERMINAL":
                if not isinstance(fc_sec, dict) or fc_sec.get("operation_scope") != "COMPLETE_FRACTURE":
                    _issue(issues, "FORCE_CONTINUITY_FAIL",
                           "NEAR_ZERO_COMPLETE_FRACTURE_TERMINAL requires COMPLETE_FRACTURE connectivity", "force")
                checks["force_continuity"] = {
                    "force_mode": f_mode, "donor_rf2_kN": donor, "receiver_step1_rf2_kN": recv,
                }
            elif donor < DONOR_RF2_FLOOR_KN:
                _issue(issues, "MISSING_EVIDENCE",
                       "donor_rf2_kN=%.3e below floor %.3e" % (donor, DONOR_RF2_FLOOR_KN), "force")
            else:
                recomputed = 100.0 * (recv - donor) / donor
                if abs(recomputed - delta) > 1e-9 * max(1.0, abs(recomputed)):
                    _issue(issues, "FORCE_DELTA_INCONSISTENT",
                           "claimed delta_pct=%.12g != recomputed %.12g" % (delta, recomputed), "force")
                checks["force_continuity"] = {
                    "force_mode": f_mode, "donor_rf2_kN": donor,
                    "receiver_step1_rf2_kN": recv, "recomputed_delta_pct": recomputed,
                    "max_pct": FORCE_CONTINUITY_MAX_PCT,
                }
                if abs(recomputed) > FORCE_CONTINUITY_MAX_PCT:
                    _issue(issues, "FORCE_CONTINUITY_FAIL",
                           "recomputed force discontinuity %.4f%% exceeds +/-%.1f%%"
                           % (recomputed, FORCE_CONTINUITY_MAX_PCT), "force")

        du2 = force.get("hold_u2_donor_mm")
        ru2 = force.get("hold_u2_receiver_mm")
        u2_err = force.get("hold_u2_err_mm")
        if not _is_finite_number(du2) or not _is_finite_number(ru2) or not _is_finite_number(u2_err):
            _issue(issues, "MISSING_EVIDENCE",
                   "force hold_u2_donor_mm, hold_u2_receiver_mm and hold_u2_err_mm are mandatory", "force")
        else:
            rec_u2_err = abs(float(ru2) - float(du2))
            _require_json_field(issues, f_payload, "hold_u2_donor_mm", float(du2), "force", "force")
            _require_json_field(issues, f_payload, "hold_u2_receiver_mm", float(ru2), "force", "force")
            if abs(float(u2_err) - rec_u2_err) > 1e-12:
                _issue(issues, "PAYLOAD_MISMATCH",
                       "claimed hold_u2_err_mm=%.12g != |ru2-du2|=%.12g" % (float(u2_err), rec_u2_err), "force")
            if rec_u2_err > HOLD_U2_ERR_MAX_MM:
                _issue(issues, "HOLD_DISPLACEMENT_MISMATCH",
                       "recomputed hold_u2_err=%.3e > %.3e" % (rec_u2_err, HOLD_U2_ERR_MAX_MM), "force")

    # ---- CBV2-BLOCK-02/05: Energy continuity + raw non-double-counted balance
    energy = record["energy"]
    if not isinstance(energy, dict):
        _issue(issues, "MISSING_EVIDENCE", "energy must be a dict", "energy")
    else:
        e_payload = _load_required_json_artifact(
            issues, energy.get("evidence_sha256"), energy.get("evidence_artifact_path"),
            "energy", "energy.evidence"
        )
        _check_payload_provenance(issues, e_payload, ident, "energy", "energy")
        comps = energy.get("components")
        abs_comps = energy.get("absolute_kNmm")
        if not isinstance(comps, dict):
            _issue(issues, "MISSING_EVIDENCE", "energy components missing", "energy")
        else:
            for key in ("elastic_delta_pct", "fracture_delta_pct", "total_delta_pct"):
                v = comps.get(key)
                if not _is_finite_number(v):
                    _issue(issues, "MISSING_EVIDENCE", "energy %s missing" % key, "energy")
                    continue
                vf = float(v)
                cname = key.replace("_delta_pct", "")
                if require_raw_energy or (isinstance(abs_comps, dict) and cname in abs_comps):
                    pair = abs_comps.get(cname) if isinstance(abs_comps, dict) else None
                    if not isinstance(pair, dict) or not _is_finite_number(pair.get("donor")) \
                            or not _is_finite_number(pair.get("receiver")) or float(pair["donor"]) <= 0.0 \
                            or float(pair["receiver"]) < 0.0:
                        _issue(issues, "MISSING_EVIDENCE",
                               "energy.absolute_kNmm.%s missing or non-positive donor" % cname, "energy")
                    else:
                        rec_pct = 100.0 * (float(pair["receiver"]) - float(pair["donor"])) / float(pair["donor"])
                        if abs(rec_pct - vf) > 1e-6 * max(1.0, abs(rec_pct)):
                            _issue(issues, "ENERGY_DELTA_INCONSISTENT",
                                   "claimed %s=%.12g != recomputed %.12g" % (key, vf, rec_pct), "energy")
                        _require_json_field(issues, e_payload, "%s_donor_kNmm" % cname, float(pair["donor"]), "energy", "energy")
                        _require_json_field(issues, e_payload, "%s_receiver_kNmm" % cname, float(pair["receiver"]), "energy", "energy")
                        vf = rec_pct
                if abs(vf) > ENERGY_CONTINUITY_MAX_PCT:
                    _issue(issues, "ENERGY_GATE_FAILURE",
                           "%s=%.4f%% exceeds %.1f%%" % (key, vf, ENERGY_CONTINUITY_MAX_PCT), "energy")
            checks["energy_continuity"] = {"components": comps, "max_pct": ENERGY_CONTINUITY_MAX_PCT}

        bal = energy.get("balance_residual_kNmm")
        bal_inputs = energy.get("balance_terms_kNmm")
        if not _is_finite_number(bal):
            _issue(issues, "MISSING_EVIDENCE", "balance_residual_kNmm missing/non-finite", "energy")
        else:
            balf = float(bal)
            req_bkeys = ("elastic", "fracture", "total", "external_work")
            if not isinstance(bal_inputs, dict) or not all(_is_finite_number(bal_inputs.get(k)) for k in req_bkeys):
                _issue(issues, "MISSING_EVIDENCE",
                       "energy.balance_terms_kNmm must contain elastic, fracture, total, external_work", "energy")
            elif any(float(bal_inputs[k]) < 0.0 for k in req_bkeys):
                _issue(issues, "ENERGY_GATE_FAILURE",
                       "energy balance terms cannot be negative: %r" % (bal_inputs,), "energy")
            else:
                el_v = float(bal_inputs["elastic"])
                fr_v = float(bal_inputs["fracture"])
                tot_v = float(bal_inputs["total"])
                ext_v = float(bal_inputs["external_work"])
                if abs(tot_v - (el_v + fr_v)) > ENERGY_BALANCE_TOLERANCE:
                    _issue(issues, "ENERGY_BALANCE_INCONSISTENT",
                           "total=%.12g disagrees with elastic+fracture=%.12g (no double-counting/omission)"
                           % (tot_v, el_v + fr_v), "energy")
                rec_bal = tot_v - ext_v
                _require_json_field(issues, e_payload, "balance_residual_kNmm", balf, "energy", "energy")
                for k in req_bkeys:
                    _require_json_field(issues, e_payload, "balance_%s_kNmm" % k, float(bal_inputs[k]), "energy", "energy")
                if abs(rec_bal - balf) > 1e-12:
                    _issue(issues, "ENERGY_BALANCE_INCONSISTENT",
                           "claimed balance=%.12g != recomputed (total-external_work)=%.12g" % (balf, rec_bal), "energy")
                balf = rec_bal
            if abs(balf) > ENERGY_BALANCE_TOLERANCE:
                _issue(issues, "ENERGY_GATE_FAILURE",
                       "energy balance residual %.3e > %.3e" % (balf, ENERGY_BALANCE_TOLERANCE), "energy")
            checks["energy_balance"] = {"balance_residual_kNmm": balf, "tolerance": ENERGY_BALANCE_TOLERANCE}

    # ---- Section 6 R05..R12 criteria --------------------------------------
    _evaluate_section6_extensions(record, ident, issues, checks, required=require_section6)
    return _result(issues, checks)


def _evaluate_section6_extensions(record, ident, issues, checks, required):
    ht = record.get("history_transfer")
    if ht is not None or required:
        if not isinstance(ht, dict):
            _issue(issues, "MISSING_EVIDENCE", "history_transfer missing/invalid", "history_transfer")
        else:
            ht_payload = _load_required_json_artifact(
                issues, ht.get("evidence_sha256"), ht.get("evidence_artifact_path"),
                "history_transfer", "history_transfer.evidence"
            )
            _check_payload_provenance(issues, ht_payload, ident, "history_transfer", "history_transfer")
            cov = ht.get("gp_coverage_fraction")
            hmin = ht.get("h_min")
            mdh = ht.get("min_delta_h")
            if not (_is_finite_number(cov) and float(cov) == 1.0
                    and _is_finite_number(hmin) and float(hmin) >= 0.0
                    and _is_finite_number(mdh) and float(mdh) >= HISTORY_DELTA_TOL
                    and ht.get("conservative_lb_pass") is True):
                _issue(issues, "HISTORY_TRANSFER_FAIL",
                       "R05 history transfer check failed: %r" % (ht,), "history_transfer")
            else:
                _require_json_field(issues, ht_payload, "gp_coverage_fraction", float(cov), "history_transfer", "history_transfer")
                _require_json_field(issues, ht_payload, "conservative_lb_pass", True, "history_transfer", "history_transfer")
                _require_json_field(issues, ht_payload, "h_min", float(hmin), "history_transfer", "history_transfer")
                _require_json_field(issues, ht_payload, "min_delta_h", float(mdh), "history_transfer", "history_transfer")
            checks["history_transfer"] = ht

    # CBV2-BLOCK-01 / G0-R01 / G0-R09: residuals + full authentication + geometric T-junction MPC verification
    eq = record.get("equilibrium")
    mesh_meta_eq = _reconstruct_physical_mesh_and_mpcs((ident or {}).get("receiver_mesh_artifact_path"))
    if eq is not None or required:
        if not isinstance(eq, dict):
            _issue(issues, "MISSING_EVIDENCE", "equilibrium missing/invalid", "equilibrium")
        else:
            eq_payload = _load_required_json_artifact(
                issues, eq.get("evidence_sha256"), eq.get("evidence_artifact_path"),
                "equilibrium", "equilibrium.evidence"
            )
            _check_payload_provenance(issues, eq_payload, ident, "equilibrium", "equilibrium")
            res_checks = [
                ("phase_stationarity_inf", PHASE_STATIONARITY_MAX),
                ("mech_free_dof_inf", MECH_RESIDUAL_MAX),
                ("dirichlet_rf_inf", MECH_RESIDUAL_MAX),
                ("rp_coupling_inf", MECH_RESIDUAL_MAX),
            ]
            ok = True
            for rkey, rtol in res_checks:
                rok = _check_nonneg_residual(issues, eq, rkey, rtol)
                ok = rok and ok
                if rok:
                    _require_json_field(issues, eq_payload, rkey, float(eq[rkey]), "equilibrium", "equilibrium")

            has_hanging = eq.get("has_hanging_nodes")
            if not isinstance(has_hanging, bool):
                _issue(issues, "EQUILIBRIUM_GATE_FAIL", "equilibrium.has_hanging_nodes is mandatory bool", "equilibrium")
                ok = False
            else:
                if not mesh_meta_eq["known"]:
                    _issue(issues, "UNAUTHENTICATED_EVIDENCE",
                           "G0-R09: cannot verify geometric hanging nodes without physical mesh", "equilibrium")
                    ok = False
                else:
                    for m_err in mesh_meta_eq.get("mpc_errors", []):
                        _issue(issues, "EQUILIBRIUM_GATE_FAIL", "G0-R09: " + m_err, "equilibrium")
                        ok = False
                    if mesh_meta_eq["has_hanging_nodes"] and not has_hanging:
                        _issue(issues, "EQUILIBRIUM_GATE_FAIL",
                               "G0-R09: equilibrium.has_hanging_nodes=false contradicts geometric T-junctions in physical mesh", "equilibrium")
                        ok = False
                    if isinstance(eq_payload, dict) and _is_strict_int(eq_payload.get("hanging_equation_count")):
                        if eq_payload["hanging_equation_count"] != mesh_meta_eq["hanging_equation_count"]:
                            _issue(issues, "PAYLOAD_MISMATCH",
                                   "eq payload hanging_equation_count=%d != geometric expected %d"
                                   % (eq_payload["hanging_equation_count"], mesh_meta_eq["hanging_equation_count"]), "equilibrium")
                if has_hanging:
                    ok = _check_nonneg_residual(issues, eq, "mpc_kinematic_inf", MPC_KINEMATIC_MAX) and ok
                    if _is_finite_number(eq.get("mpc_kinematic_inf")):
                        _require_json_field(issues, eq_payload, "mpc_kinematic_inf", float(eq["mpc_kinematic_inf"]), "equilibrium", "equilibrium")
            checks["equilibrium"] = eq

    # CBV2-BLOCK-04 / G0-R02: authenticated restart_and_rollback & causal_refinement
    rr = record.get("restart_and_rollback")
    if rr is not None or required:
        if not isinstance(rr, dict):
            _issue(issues, "RESTART_OR_ROLLBACK_FAIL", "restart_and_rollback missing/invalid", "restart_and_rollback")
        else:
            rr_payload = _load_required_json_artifact(
                issues, rr.get("evidence_sha256"), rr.get("evidence_artifact_path"),
                "restart_and_rollback", "restart_and_rollback.evidence"
            )
            _check_payload_provenance(issues, rr_payload, ident, "restart_and_rollback", "restart_and_rollback")
            if not (rr.get("restart_parity_pass") is True
                    and rr.get("rollback_verified") is True
                    and rr.get("trial_contamination_detected") is False):
                _issue(issues, "RESTART_OR_ROLLBACK_FAIL",
                       "R09/R10 restart/rollback verification failed", "restart_and_rollback")
            else:
                _require_json_field(issues, rr_payload, "restart_parity_pass", True, "restart_and_rollback", "restart_and_rollback")
                _require_json_field(issues, rr_payload, "rollback_verified", True, "restart_and_rollback", "restart_and_rollback")
                _require_json_field(issues, rr_payload, "trial_contamination_detected", False, "restart_and_rollback", "restart_and_rollback")
            checks["restart_and_rollback"] = rr

    cr = record.get("causal_refinement")
    if cr is not None or required:
        if not isinstance(cr, dict):
            _issue(issues, "CAUSAL_REFINEMENT_FAIL", "causal_refinement missing/invalid", "causal_refinement")
        else:
            cr_payload = _load_required_json_artifact(
                issues, cr.get("evidence_sha256"), cr.get("evidence_artifact_path"),
                "causal_refinement", "causal_refinement.evidence"
            )
            _check_payload_provenance(issues, cr_payload, ident, "causal_refinement", "causal_refinement")
            if not (cr.get("donor_cutoff_only") is True
                    and cr.get("future_corridor_seeded") is False
                    and cr.get("mesh_changed_physically") is True):
                _issue(issues, "CAUSAL_REFINEMENT_FAIL",
                       "R11 causal refinement verification failed", "causal_refinement")
            else:
                _require_json_field(issues, cr_payload, "donor_cutoff_only", True, "causal_refinement", "causal_refinement")
                _require_json_field(issues, cr_payload, "future_corridor_seeded", False, "causal_refinement", "causal_refinement")
                _require_json_field(issues, cr_payload, "mesh_changed_physically", True, "causal_refinement", "causal_refinement")
            checks["causal_refinement"] = cr

    # CBV2-BLOCK-04 / G0-R02 / G0-R03: authenticated fracture_connectivity separating 5-hole vs 7-hole Case 4
    fc = record.get("fracture_connectivity")
    if fc is not None or required:
        if not isinstance(fc, dict) or not fc:
            _issue(issues, "FRACTURE_CONNECTIVITY_FAIL",
                   "R12 fracture_connectivity missing/empty", "fracture_connectivity")
        else:
            fc_payload = _load_required_json_artifact(
                issues, fc.get("evidence_sha256"), fc.get("evidence_artifact_path"),
                "fracture_connectivity", "fracture_connectivity.evidence"
            )
            _check_payload_provenance(issues, fc_payload, ident, "fracture_connectivity", "fracture_connectivity")
            cm = fc.get("connectivity_method")
            scope = fc.get("operation_scope")
            if cm not in ALLOWED_CONNECTIVITY_METHODS or cm == "global_max_proxy":
                _issue(issues, "FRACTURE_CONNECTIVITY_FAIL",
                       "R12 invalid connectivity_method=%r" % (cm,), "fracture_connectivity")
            if scope not in ALLOWED_OPERATION_SCOPES:
                _issue(issues, "FRACTURE_CONNECTIVITY_FAIL",
                       "R12 operation_scope must be INTERMEDIATE_TRANSITION or COMPLETE_FRACTURE, got %r" % (scope,),
                       "fracture_connectivity")
            _require_json_field(issues, fc_payload, "connectivity_method", cm, "fracture_connectivity", "fracture_connectivity")
            _require_json_field(issues, fc_payload, "operation_scope", scope, "fracture_connectivity", "fracture_connectivity")

            cid_upper = str((ident or {}).get("case_id", "")).upper()
            rec_mesh_sha = str((ident or {}).get("receiver_mesh_sha256", "")).upper()
            don_mesh_sha = str((ident or {}).get("donor_mesh_sha256", "")).upper()
            if cid_upper in ("CASE4_FIVEHOLE_DIAGNOSTIC", "CASE_4_FIVEHOLE_DIAGNOSTIC", "CASE4_FIVEHOLE"):
                if not _is_strict_int(fc.get("n_holes")) or fc.get("n_holes") != 5:
                    _issue(issues, "GEOMETRY_IDENTITY_MISMATCH",
                           "CASE4_FIVEHOLE_DIAGNOSTIC requires n_holes=5", "fracture_connectivity")
                _require_json_field(issues, fc_payload, "n_holes", 5, "fracture_connectivity", "fracture_connectivity")
                ligs = fc.get("ligaments")
                req_ligs = ("h1-h2", "h2-h3", "h3-h4", "h4-h5")
                if not isinstance(ligs, dict) or not all(
                    isinstance(ligs.get(k), str) and ligs.get(k) in ALLOWED_LIGAMENT_STATES for k in req_ligs
                ):
                    _issue(issues, "FRACTURE_CONNECTIVITY_FAIL",
                           "Five-hole diagnostic requires all 4 ligaments (h1-h2..h4-h5)", "fracture_connectivity")
                else:
                    p_ligs = (fc_payload or {}).get("ligaments") if isinstance(fc_payload, dict) else None
                    if not isinstance(p_ligs, dict):
                        _issue(issues, "PAYLOAD_MISMATCH", "connectivity payload missing ligaments", "fracture_connectivity")
                    else:
                        for lk in req_ligs:
                            _require_json_field(issues, p_ligs, lk, ligs[lk], "fracture_connectivity", "fracture_connectivity.ligaments")
                    if scope == "COMPLETE_FRACTURE" and not all(ligs[k] == "SEVERED" for k in req_ligs):
                        _issue(issues, "FRACTURE_CONNECTIVITY_FAIL",
                               "Five-hole COMPLETE_FRACTURE requires all 4 ligaments SEVERED: %r" % (ligs,),
                               "fracture_connectivity")
            elif cid_upper.startswith("CASE_4") or cid_upper.startswith("CASE4") or cid_upper.startswith("CASE_5_SEVEN") or cid_upper.startswith("CASE5_SEVEN"):
                # Thesis Case 4 = Seven-Hole Plate (must NEVER accept five-hole geometry/4-ligament shortcut)
                if FIVEHOLE_DECK_SHA256 in (rec_mesh_sha, don_mesh_sha):
                    _issue(issues, "GEOMETRY_IDENTITY_MISMATCH",
                           "G0-R03: five-hole geometry cannot satisfy thesis Case 4 seven-hole benchmark", "fracture_connectivity")
                if not _is_strict_int(fc.get("n_holes")) or fc.get("n_holes") != 7:
                    _issue(issues, "GEOMETRY_IDENTITY_MISMATCH",
                           "G0-R03: thesis Case 4 requires n_holes=7 (seven-hole plate)", "fracture_connectivity")
                _require_json_field(issues, fc_payload, "n_holes", 7, "fracture_connectivity", "fracture_connectivity")
                if mesh_meta_eq.get("n_holes") is not None and mesh_meta_eq["n_holes"] != 7:
                    _issue(issues, "GEOMETRY_IDENTITY_MISMATCH",
                           "G0-R03: mesh n_holes=%s disagrees with seven-hole Case 4" % mesh_meta_eq["n_holes"],
                           "fracture_connectivity")
                lgraph = fc.get("ligament_graph")
                if not isinstance(lgraph, dict) or not all(
                    isinstance(lgraph.get(e), str) and lgraph.get(e) in ALLOWED_LIGAMENT_STATES
                    for e in SEVENHOLE_REQUIRED_EDGES
                ):
                    _issue(issues, "FRACTURE_CONNECTIVITY_FAIL",
                           "G0-R03: seven-hole Case 4 requires full ligament_graph covering %r" % (SEVENHOLE_REQUIRED_EDGES,),
                           "fracture_connectivity")
                else:
                    p_lg = (fc_payload or {}).get("ligament_graph") if isinstance(fc_payload, dict) else None
                    if not isinstance(p_lg, dict):
                        _issue(issues, "PAYLOAD_MISMATCH", "connectivity payload missing ligament_graph", "fracture_connectivity")
                    else:
                        for ek in SEVENHOLE_REQUIRED_EDGES:
                            _require_json_field(issues, p_lg, ek, lgraph[ek], "fracture_connectivity", "fracture_connectivity.ligament_graph")
                    if scope == "COMPLETE_FRACTURE":
                        # Verify connected path of SEVERED ligaments from left_edge to right_edge
                        adj = {}
                        for edge, st in lgraph.items():
                            if st == "SEVERED" and "-" in edge:
                                u_n, v_n = edge.split("-", 1)
                                adj.setdefault(u_n, set()).add(v_n)
                                adj.setdefault(v_n, set()).add(u_n)
                        seen_n, stack = set(), ["left_edge"]
                        while stack:
                            cur = stack.pop()
                            if cur in seen_n:
                                continue
                            seen_n.add(cur)
                            stack.extend(adj.get(cur, set()) - seen_n)
                        if "right_edge" not in seen_n:
                            _issue(issues, "FRACTURE_CONNECTIVITY_FAIL",
                                   "G0-R03: seven-hole COMPLETE_FRACTURE lacks boundary-to-boundary SEVERED ligament path",
                                   "fracture_connectivity")
            elif scope == "COMPLETE_FRACTURE":
                if fc.get("reaches_right_boundary") is not True:
                    _issue(issues, "FRACTURE_CONNECTIVITY_FAIL",
                           "COMPLETE_FRACTURE requires reaches_right_boundary=True", "fracture_connectivity")
                _require_json_field(issues, fc_payload, "reaches_right_boundary", True, "fracture_connectivity", "fracture_connectivity")
            checks["fracture_connectivity"] = fc


def _result(issues, checks):
    return {
        "spec_id": GATE_SPEC_ID,
        "verdict": "PASS" if not issues else "REJECT",
        "passed": not issues,
        "issues": issues,
        "checks": checks,
        "tolerance": DAMAGE_TOLERANCE,
        "mech_residual_max_kN": MECH_RESIDUAL_MAX,
        "threshold_note": "Shared native gate mechanical residual limit is 1e-7 kN (distinct from earlier Case 3 offline solver mechanical tolerance 1e-10 kN).",
        "global_max_is_diagnostic_only": True,
        "evidence_authentication": "disk rehash + typed JSON schema + identity binding + CBV2-BLOCK-01..05 + G0-R01..R03",
    }
