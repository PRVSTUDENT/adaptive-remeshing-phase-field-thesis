"""Cross-benchmark adapter for the H15 consistent-history coupled diagnostic.

Constants/mapping only: this module NEVER changes the numerical kernel
(scripts/validation/reduced_space_pdas_newton.py +
generate_1427139_forensics_and_figure._assemble_monolithic), physics,
frozen UEL, or thresholds. It supplies, per benchmark, exactly what the
Case-3 driver hard-codes:

- per-case PROPS (l0, Gc, E, nu, k) parsed/declared, never assumed;
- generic CPE4/CPE3 deck parsing (nodes, quads, tris, sets) with the
  16-entry NSET card-wrap trap handled by counting wrapped ids;
- single-DOF BC maps (N_BOTTOM U2-only, N_PIN/N_TOP U1-only) with the
  RP node (999999) excluded from mesh DOFs and top-U2 rigid ties
  (``*EQUATION``) represented as RP-condensed constraints;
- GP history contract: quad hq (nq,4) in assembler 2x2 order, tri ht (nt,);
- threshold triple kept strictly separate (strict 1e-12 / experimental
  1e-10 / production 1e-6 stationarity, 1e-7 feasibility).

All functions are pure/offline and fixture-tested; no Abaqus, no HPC.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

THR_STRICT = 1e-12          # diagnostic acceptance: ALL blocks strictly <
THR_EXPERIMENTAL = 1e-10    # token+flag gated continuation only, recorded separately
THR_INTERMEDIATE = 1e-11
PROD_STATIONARITY = 1e-6    # production commit tolerance (UEL), never a diagnostic pass
PROD_FEASIBILITY = 1e-7     # deck PROPS(11) override

CASE_PROPS = {
    # (l0, Gc, E_GPa, nu, k) -- Case 3 shown for contrast; do not reuse for PK cases.
    "case1_mode1": (0.0075, 0.0027, 210.0, 0.30, 1e-7),
    "case2_offaxis_hole": (0.0075, 0.0027, 210.0, 0.30, 1e-7),
    "case4_seven_hole": (0.008, 0.0027, 210.0, 0.30, 1e-7),
    "case3_reference": (0.2850, 0.002280, 210.0, 0.30, 1e-7),
}

# Single-DOF-per-set BC semantics (PK EDGE_PULL decks).
# value: {dof: prescribed} with dof 1=U1, 2=U2. RP U2 prescribes the pull.
BC_MAP = {
    "N_BOTTOM": {2: 0.0},
    "N_PIN": {1: 0.0},
    "N_TOP": {1: 0.0},
    "N_RP": {2: None},  # None -> pull amplitude from step BC (per-step)
}
CASE3_BC_MAP = {  # contrast only: both-DOF sets, must never be applied to PK decks
    "N_LOWER_HOLE": {1: 0.0, 2: 0.0},
    "N_UPPER_HOLE": {1: 0.0, 2: None},
    "N_RP": {2: None},
}


@dataclass
class DeckModel:
    nodes: dict = field(default_factory=dict)       # nid -> (x, y)
    quads: dict = field(default_factory=dict)       # eid -> [n1..n4]
    tris: dict = field(default_factory=dict)        # eid -> [n1..n3]
    nsets: dict = field(default_factory=dict)       # name -> [nid]
    equations: list = field(default_factory=list)   # (node_a, dof_a, node_b, dof_b, coeff)
    uel_props: tuple | None = None                  # parsed *UEL PROPERTY line
    deck_sha256: str = ""


def sha256_file(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest().upper()


def parse_pk_deck(path) -> DeckModel:
    """Generic CPE4/CPE3 + U-element deck parser (wrapped cards handled).

    Returns physical connectivity from the CPE4/CPE3 (UMAT) blocks when
    present, else from U1/U3 phase blocks. RP (999999) is kept only in
    nsets, never in nodes connectivity unless it appears as a mesh node.
    """
    p = Path(path)
    model = DeckModel(deck_sha256=sha256_file(p))
    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    i = 0
    n = len(lines)
    def _ids(start):
        out, j = [], start
        while j < n and not lines[j].lstrip().startswith("*"):
            out += [t for t in re.split(r"[,\s]+", lines[j].strip()) if t]
            j += 1
        return out, j
    while i < n:
        ln = lines[i]
        up = ln.upper()
        m = re.match(r"\s*\*NODE\b", up)
        if m:
            j = i + 1
            while j < n and not lines[j].lstrip().startswith("*"):
                parts = [t.strip() for t in lines[j].split(",") if t.strip()]
                if len(parts) >= 3:
                    try:
                        model.nodes[int(parts[0])] = (float(parts[1]), float(parts[2]))
                    except ValueError:
                        pass
                j += 1
            i = j; continue
        m = re.match(r"\s*\*ELEMENT,\s*TYPE=(\S+)", up)
        if m:
            etype = m.group(1).rstrip(",")
            m2 = re.search(r"ELSET=(\S+)", up)
            elset = m2.group(1).rstrip(",") if m2 else ""
            j = i + 1
            while j < n and not lines[j].lstrip().startswith("*"):
                parts = [t.strip() for t in lines[j].split(",") if t.strip()]
                if len(parts) >= 2:
                    try:
                        eid = int(parts[0]); conn = [int(x) for x in parts[1:]]
                    except ValueError:
                        j += 1; continue
                    # Prefer physical CPE blocks; fall back to U-phase blocks.
                    if etype.startswith("CPE4") or (etype == "U1" and eid not in model.quads and not any(True for _ in ()) and elset.upper().startswith("PHASE")):
                        if etype.startswith("CPE4") or eid not in model.quads:
                            model.quads[eid] = conn[:4]
                    elif etype.startswith("CPE3") or etype == "U3":
                        if etype.startswith("CPE3") or eid not in model.tris:
                            model.tris[eid] = conn[:3]
                j += 1
            i = j; continue
        m = re.match(r"\s*\*NSET,\s*NSET=(\S+)", up)
        if m:
            name = m.group(1).rstrip(",")
            ids, j = _ids(i + 1)
            model.nsets[name] = [int(x) for x in ids]
            i = j; continue
        if up.strip().startswith("*EQUATION"):
            # *EQUATION then count line then count lines; record raw terms.
            if i + 1 < n:
                try:
                    cnt = int(lines[i + 1].split(",")[0].strip())
                except ValueError:
                    cnt = 0
                terms = []
                for k in range(cnt):
                    if i + 2 + k < n:
                        terms.append(lines[i + 2 + k].strip())
                model.equations.append(terms)
                i += 2 + cnt; continue
            i += 1; continue
        if up.strip().startswith("*UEL PROPERTY"):
            if i + 1 < n:
                vals = [t.strip() for t in lines[i + 1].split(",") if t.strip()]
                try:
                    model.uel_props = tuple(float(v) for v in vals[:6])
                except ValueError:
                    pass
            i += 1; continue
        i += 1
    return model


def deck_props_match_case(model: DeckModel, case_key: str) -> bool:
    """True iff first-5 *UEL PROPERTY values equal the case PROPS (tol exact)."""
    want = CASE_PROPS[case_key]
    if model.uel_props is None or len(model.uel_props) < 5:
        return False
    return all(abs(a - b) <= 1e-12 * max(1.0, abs(b)) for a, b in zip(model.uel_props[:5], want))


def rp_condensed_free_dofs(model: DeckModel, pull_amp: float):
    """Free phase/mech DOF bookkeeping with RP condensation.

    Returns (mesh_nids_sorted, fixed_mech, prescribed_mech) where
    prescribed_mech maps (nid, dof1based) -> value for N_BOTTOM/N_PIN/N_TOP
    single-DOF constraints, and RP pull is represented ONLY as the scalar
    amplitude (top-U2 nodes are tied to RP via *EQUATION and eliminated;
    their U2 equals pull_amp, they are not free DOFs). RP id itself is
    excluded from mesh_nids.
    """
    mesh = sorted(n for n in model.nodes if n != 999999)
    fixed = {}
    for sname, dofs in BC_MAP.items():
        if sname == "N_RP":
            continue
        for nid in model.nsets.get(sname, []):
            for dof, val in dofs.items():
                fixed[(nid, dof)] = val
    prescribed = dict(fixed)
    for nid in model.nsets.get("N_TOP", []):
        prescribed[(nid, 2)] = pull_amp  # condensed: value known, not free
    return mesh, fixed, prescribed


def gp_history_shapes(n_quad: int, n_tri: int):
    """GP contract: quad 2x2=(nq,4) assembler order, tri single GP=(nt,)."""
    return (n_quad, 4), (n_tri,)


def classify_thresholds(mech: float, phase: float, proj: float, combined: float):
    """Return pass flags at strict/experimental/production WITHOUT merging.

    Strict/experimental require ALL blocks finite and strictly <. Production
    stationarity (1e-6) is reported for audit context only and can never
    satisfy strict/experimental.
    """
    import math
    blocks = (mech, phase, proj, combined)
    def _all_pass(thr):
        return all(math.isfinite(v) and v < thr for v in blocks)
    return {
        "pass_strict_1e-12": _all_pass(THR_STRICT),
        "pass_experimental_1e-10": _all_pass(THR_EXPERIMENTAL),
        "pass_intermediate_1e-11": _all_pass(THR_INTERMEDIATE),
        "production_stationarity_ok_1e-6": bool(phase < PROD_STATIONARITY),
        "blocks": {"mechanical_inf": mech, "phase_stationarity_inf": phase,
                   "projection_inf": proj, "combined_inf": combined},
    }
