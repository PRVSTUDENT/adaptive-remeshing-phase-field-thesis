# -*- coding: utf-8 -*-
"""
Shared Deck, Contract & Bounded HPC Package Builder V2 (EXP_V5 + FIX-13)
========================================================================
Generates geometry-agnostic, Abaqus-executable 3-layer Method C decks,
authentic EXP_V5 (457CBAA0...) contract/obstacle artifacts, guarded PBS
scripts (dual-channel notifications + n2_execution_guard), and bounded
Stage-1 Datacheck / Stage-2 Solve manifests for:
  - Gate G0: PK_EXP5_PATCH_EQ_Q1 (13-el 2:1 FIX-13 hanging-node *EQUATION
    + nonzero transferred d_lb=0.50 native EXP_V5 qualification patch)
  - P0 Case 1 C00: PK_C1_C00_EXP5_DONOR (canonical 2,906-el coarse donor)
  - P0 Case 1 C01 template: PK_C1_C01_EXP5_FIX13_PROTO (verified offline
    against FIX-13; requires authentic PK_C1_C00_EXP5_DONOR state before run)
  - P1 Case 2 C00: PK_C2_C00_EXP5_DONOR (canonical 2,906-el RIKS donor)
  - P2 Case 4: PK_C4_EXP5_FIVEHOLE_T1 (13,163-el five-hole EXP_V5 + RIKS)

Never submits jobs, modifies frozen CE8D5EDC/EXP_V4, or weakens gates.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
from typing import Any, Dict, List, Optional, Set, Tuple

REPO_ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
V1_REG = REPO_ROOT / "results" / "validation" / "cross_benchmark_regression_v1"
A6_MAT = (
    REPO_ROOT
    / "models"
    / "pandey_kumar_mode1"
    / "329_agent6_c00_pipeline"
    / "A6_IRR_EXP_OBSTACLE_V1"
    / "run_irr_exp_obstacle_v1_matrix.py"
)

for _p in (str(REPO_ROOT), str(HERE), str(V1_REG)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import donor_space_refiner_v2 as refiner  # noqa: E402
import shared_benchmark_adapters as sba  # noqa: E402

EXP_V5_REL = "models/pandey_kumar_mode1/334_crossbench_committed_obstacle_v1/f42_mixed_uel_committed_obstacle_exp_v5.for"
EXP_V5_SHA256 = "457CBAA00A8D8FC8465A9A8ADA605F69DF410280DA2F9369FC7AB52B565A3E6D"
EXP_V5_ANCHOR = "71DCF4ADAD5A6AC3741A7A3845F27B050FBC5D6F3AEDA7164C314E3F76B6B96B"
NOTIF_SH_REL = "scripts/hpc/notifications/job_notifications.sh"
GUARD_PY_REL = "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/n2_execution_guard.py"

OUT_PKG_ROOT = REPO_ROOT / "models" / "pandey_kumar_mode1" / "335_crossbench_exp_v5_packages"


def _load_a6_module():
    spec = importlib.util.spec_from_file_location("a6_mat_v2", str(A6_MAT))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sha256_bytes_lower(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().lower()


def sha256_file_lower(path: Path) -> str:
    return sha256_bytes_lower(path.read_bytes())


def sha256_str_lower(text: str) -> str:
    return sha256_bytes_lower(text.encode("utf-8"))


def verify_pinned_exp_v5() -> Path:
    p = REPO_ROOT / EXP_V5_REL
    if not p.is_file():
        raise FileNotFoundError(f"Missing EXP_V5 source: {p}")
    actual = sha256_file_lower(p).upper()
    if actual != EXP_V5_SHA256:
        raise RuntimeError(f"EXP_V5 SHA256 mismatch: expected {EXP_V5_SHA256}, got {actual}")
    txt = p.read_text(encoding="latin-1")
    if EXP_V5_ANCHOR[:32] not in txt or EXP_V5_ANCHOR[32:] not in txt:
        raise RuntimeError(f"EXP_V5 anchor {EXP_V5_ANCHOR} halves not embedded in {p.name}")
    return p


def _write_wrapped_nset(lines: List[str], name: str, nids: List[int]) -> None:
    lines.append(f"*NSET, NSET={name}")
    s_nids = sorted(set(int(n) for n in nids))
    for i in range(0, len(s_nids), 12):
        lines.append(", ".join(str(n) for n in s_nids[i : i + 12]))


def _validate_mesh_contiguous(
    nodes: Dict[int, Tuple[float, float]],
    quads: Dict[int, List[int]],
    tris: Dict[int, List[int]],
) -> Tuple[int, int]:
    nn = len(nodes)
    if sorted(nodes.keys()) != list(range(1, nn + 1)):
        raise RuntimeError(f"Physical node IDs must be contiguous 1..{nn}")
    nphys = len(quads) + len(tris)
    all_eids = sorted(list(quads.keys()) + list(tris.keys()))
    if all_eids != list(range(1, nphys + 1)):
        raise RuntimeError(f"Physical element IDs must be contiguous 1..{nphys}")
    return nn, nphys


def write_exp_v5_contract_files(
    pkg_dir: Path,
    job_name: str,
    inp_sha256_upper: str,
    nodes: Dict[int, Tuple[float, float]],
    quads: Dict[int, List[int]],
    tris: Dict[int, List[int]],
    lb_by_nid: Dict[int, float],
    ub_by_nid: Optional[Dict[int, float]] = None,
    *,
    campaign_id: str,
    operation_id: str,
    attempt_id: Optional[str] = None,
    auth_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Emit EXP_V5 A6EXECMODE v3 + A6ATTEMPTAUTH v1 + A6OBSTACLE v1 + SHA-256 sidecars."""
    nn, nphys = _validate_mesh_contiguous(nodes, quads, tris)
    mod = _load_a6_module()

    bounds: List[Tuple[int, float, float]] = []
    for nid in range(1, nn + 1):
        vlb = float(lb_by_nid.get(nid, 0.0))
        vub = float(ub_by_nid.get(nid, 1.0)) if ub_by_nid is not None else 1.0
        if not (0.0 <= vlb <= vub <= 1.0):
            raise ValueError(f"Invalid obstacle bound at nid={nid}: lb={vlb}, ub={vub}")
        bounds.append((nid, vlb, vub))

    elems: List[Tuple[int, int, int, List[int]]] = []
    for eid in range(1, nphys + 1):
        if eid in quads:
            conn = [int(x) for x in quads[eid]]
            if len(conn) != 4:
                raise ValueError(f"Quad eid={eid} has {len(conn)} nodes")
            elems.append((eid, 1, 4, conn))
        elif eid in tris:
            conn = [int(x) for x in tris[eid]]
            if len(conn) != 3:
                raise ValueError(f"Tri eid={eid} has {len(conn)} nodes")
            elems.append((eid, 3, 3, conn))
        else:
            raise KeyError(f"Missing eid={eid}")

    ih2, ih3 = mod.obst_digests(nn, bounds, elems)
    conn_bytes = "\n".join(
        f"{eid} {jt} {nl} " + " ".join(str(c) for c in conn) for eid, jt, nl, conn in elems
    ).encode("ascii")
    mesh_sha = hashlib.sha256(conn_bytes).hexdigest().upper()

    ob_lines = [
        "A6OBSTACLE v1",
        f"uel_anchor={EXP_V5_ANCHOR}",
        f"nphys={nphys}",
        f"nnode={nn}",
        f"mesh_sha256={mesh_sha}",
        f"d_lb_digest={mod.hex16(ih2)}",
        f"conn_digest={mod.hex16(ih3)}",
        "BEGIND_LB",
    ]
    ob_lines.extend(f"{nid} {vlb:.17g} {vub:.17g}" for nid, vlb, vub in bounds)
    ob_lines.append("ENDOFD_LB")
    ob_lines.append("BEGINCONN")
    ob_lines.extend(
        f"{eid} {jt} {nl} " + " ".join(str(c) for c in conn) for eid, jt, nl, conn in elems
    )
    ob_lines.extend(["ENDOFCONN", "ENDOFOBSTACLE"])
    ob_bytes = ("\n".join(ob_lines) + "\n").encode("ascii")

    c = {
        "magic": "A6EXECMODE v3",
        "mode": "FRESH",
        "job": job_name,
        "pred": "NONE",
        "nphys": nphys,
        "pred_dir": "NONE",
        "campaign": campaign_id,
        "operation": operation_id,
        "uel_sha256": EXP_V5_SHA256,
        "uel_anchor_sha256": EXP_V5_ANCHOR,
        "deck_sha256": inp_sha256_upper.upper(),
        "mesh_sha256": mesh_sha,
        "pred_reservation": "NONE",
        "hold_step": 0,
        "hold_inc": 0,
        "snapshot_sha256": "NONE",
        "receipt_sha256": "NONE",
        "schema": mod.SCHEMA,
        "marker_bytes": mod.MRKB,
        "attempt": attempt_id or f"{job_name}-ATTEMPT-0001",
        "auth_id": auth_id or f"{job_name}-AUTH-0001",
        "auth_sha256": None,
        "auth_digest_file": mod.AUTH_SHA,
    }
    auth_bytes = ("\n".join(mod._auth_lines(c)) + "\n").encode("ascii")
    auth_sha = mod.sha256_bytes(auth_bytes)
    c["auth_sha256"] = auth_sha
    desc_lines = [
        (f"auth_sha256={auth_sha}") if ln.startswith("auth_sha256=") else ln
        for ln in mod._desc_lines(c)
    ]
    desc_bytes = ("\n".join(desc_lines) + "\n").encode("ascii")
    desc_sha = mod.sha256_bytes(desc_bytes)
    ob_sha = mod.sha256_bytes(ob_bytes)

    pkg_dir.mkdir(parents=True, exist_ok=True)
    written: Dict[str, str] = {}
    for fname, raw in [
        (mod.DESC, desc_bytes),
        (mod.DESC_SHA, (desc_sha + "\n").encode("ascii")),
        (mod.AUTH, auth_bytes),
        (mod.AUTH_SHA, (auth_sha + "\n").encode("ascii")),
        (mod.OBST, ob_bytes),
        (mod.OBST_SHA, (ob_sha + "\n").encode("ascii")),
    ]:
        fp = pkg_dir / fname
        fp.write_bytes(raw)
        written[fname] = sha256_bytes_lower(raw)

    return {
        "nnode": nn,
        "nphys": nphys,
        "mesh_sha256": mesh_sha,
        "d_lb_digest": mod.hex16(ih2),
        "conn_digest": mod.hex16(ih3),
        "d_lb_max": max(v for _, v, _ in bounds),
        "d_lb_min": min(v for _, v, _ in bounds),
        "contract_files": written,
    }


def write_3layer_exp_v5_deck(
    out_inp: Path,
    nodes: Dict[int, Tuple[float, float]],
    quads: Dict[int, List[int]],
    tris: Dict[int, List[int]],
    *,
    bottom_nids: List[int],
    top_nids: List[int],
    pin_nid: int,
    rp_coords: Tuple[float, float],
    l0_mm: float,
    gc_kn_mm: float = 0.0027,
    e_gpa: float = 210.0,
    nu: float = 0.30,
    k_res: float = 1.0e-7,
    fix_top_u1: bool = True,
    hanging_ties: Optional[List[Tuple[int, int, int, Tuple[int, ...]]]] = None,
    d_by_nid: Optional[Dict[int, float]] = None,
    gp_h_by_elem: Optional[Dict[Tuple[int, int], float]] = None,
    step_mode: str = "DONOR_STATIC_TO_RIKS",
    u2_step1: float = 0.0050,
    u2_step2: float = 0.0100,
    job_label: str = "EXP5_MODEL",
    include_nodal_phase_output: bool = False,
    output_freq_step2: int = 5,
) -> Dict[str, Any]:
    """Write Abaqus 3-layer Method C input deck using EXP_V5 (457CBAA0...) conventions."""
    nn, num_phys = _validate_mesh_contiguous(nodes, quads, tris)
    num_phys_f = float(num_phys)
    offset_disp = num_phys
    offset_vis = 2 * num_phys

    rp_nid = max(999999, nn + 1)
    top_set = set(int(x) for x in top_nids)
    bot_set = set(int(x) for x in bottom_nids)
    eq_used: Set[Tuple[int, int]] = set((nid, 2) for nid in top_set)
    bc_fixed: Set[Tuple[int, int]] = set((nid, 2) for nid in bot_set)
    bc_fixed.add((int(pin_nid), 1))
    if fix_top_u1:
        bc_fixed.update((nid, 1) for nid in top_set)

    # Validate zero overlapping *EQUATION / *BOUNDARY on hanging midpoints
    safe_ties: List[Tuple[int, int, int, int]] = []
    if hanging_ties:
        for mid_nid, na, nb, dofs in hanging_ties:
            for dof in dofs:
                if mid_nid in top_set and dof == 2:
                    raise RuntimeError(f"Duplicate *EQUATION on N_TOP node {mid_nid} dof=2")
                if (mid_nid, dof) in bc_fixed:
                    raise RuntimeError(f"Hanging *EQUATION conflicts with *BOUNDARY at ({mid_nid}, dof={dof})")
                if (mid_nid, dof) in eq_used:
                    raise RuntimeError(f"Duplicate *EQUATION at ({mid_nid}, dof={dof})")
                eq_used.add((mid_nid, dof))
                safe_ties.append((int(mid_nid), int(dof), int(na), int(nb)))

    lines: List[str] = [
        "** ==========================================================",
        f"** Abaqus Input Deck - EXP_V5 ({EXP_V5_SHA256[:8]}) Shared Method C",
        f"** Job Label: {job_label}",
        f"** Physical Mesh: {nn} nodes, {num_phys} elements ({len(quads)} quads, {len(tris)} tris)",
        f"** Material: E={e_gpa:.1f} GPa, nu={nu:.2f}, Gc={gc_kn_mm:.6f} kN/mm, l0={l0_mm:.4f} mm, k={k_res:.1e}",
        f"** Hanging *EQUATION terms: {len(safe_ties)}",
        "** ==========================================================",
        "*HEADING",
        f"EXP_V5 Method C {job_label}",
        "*PREPRINT, ECHO=NO, MODEL=NO, HISTORY=NO",
        "*NODE, NSET=ALLNODES",
    ]
    for nid in range(1, nn + 1):
        x, y = nodes[nid]
        lines.append(f"{nid}, {x:.10e}, {y:.10e}")
    lines.append(f"{rp_nid}, {rp_coords[0]:.10e}, {rp_coords[1]:.10e}")

    if quads:
        lines.extend([
            "*USER ELEMENT, NODES=4, TYPE=U1, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM",
            "3",
            "*ELEMENT, TYPE=U1, ELSET=PHASE_QUAD",
        ])
        lines.extend(f"{eid}, " + ", ".join(str(n) for n in quads[eid]) for eid in sorted(quads))
    if tris:
        lines.extend([
            "*USER ELEMENT, NODES=3, TYPE=U3, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM",
            "3",
            "*ELEMENT, TYPE=U3, ELSET=PHASE_TRI",
        ])
        lines.extend(f"{eid}, " + ", ".join(str(n) for n in tris[eid]) for eid in sorted(tris))

    if quads:
        lines.extend([
            "*USER ELEMENT, NODES=4, TYPE=U2, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM",
            "1, 2",
            "*ELEMENT, TYPE=U2, ELSET=DISP_QUAD",
        ])
        lines.extend(f"{eid + offset_disp}, " + ", ".join(str(n) for n in quads[eid]) for eid in sorted(quads))
    if tris:
        lines.extend([
            "*USER ELEMENT, NODES=3, TYPE=U4, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM",
            "1, 2",
            "*ELEMENT, TYPE=U4, ELSET=DISP_TRI",
        ])
        lines.extend(f"{eid + offset_disp}, " + ", ".join(str(n) for n in tris[eid]) for eid in sorted(tris))

    if quads:
        lines.append("*ELEMENT, TYPE=CPE4, ELSET=umatelem_quad")
        lines.extend(f"{eid + offset_vis}, " + ", ".join(str(n) for n in quads[eid]) for eid in sorted(quads))
    if tris:
        lines.append("*ELEMENT, TYPE=CPE3, ELSET=umatelem_tri")
        lines.extend(f"{eid + offset_vis}, " + ", ".join(str(n) for n in tris[eid]) for eid in sorted(tris))

    lines.append("*ELSET, ELSET=All_elem")
    if quads and tris:
        lines.append("umatelem_quad, umatelem_tri")
    elif quads:
        lines.append("umatelem_quad")
    else:
        lines.append("umatelem_tri")
    lines.extend(["*ELSET, ELSET=umatelem", "All_elem"])

    _write_wrapped_nset(lines, "N_BOTTOM", bottom_nids)
    _write_wrapped_nset(lines, "N_TOP", top_nids)
    if include_nodal_phase_output:
        _write_wrapped_nset(lines, "N_PHYS", list(range(1, nn + 1)))
    lines.extend([f"*NSET, NSET=N_PIN\n{pin_nid}", f"*NSET, NSET=N_RP\n{rp_nid}"])

    prop_line = f"{l0_mm:.4f}, {gc_kn_mm:.6f}, {e_gpa:.1f}, {nu:.2f}, {k_res:.1e}, {num_phys_f:.1f}"
    if quads:
        lines.append(f"*UEL PROPERTY, ELSET=PHASE_QUAD\n{prop_line}")
        lines.append(f"*UEL PROPERTY, ELSET=DISP_QUAD\n{prop_line}")
    if tris:
        lines.append(f"*UEL PROPERTY, ELSET=PHASE_TRI\n{prop_line}")
        lines.append(f"*UEL PROPERTY, ELSET=DISP_TRI\n{prop_line}")

    lines.extend([
        "*SOLID SECTION, ELSET=All_elem, MATERIAL=DUMMY_MAT",
        "1.0",
        "*MATERIAL, NAME=DUMMY_MAT",
        "*USER MATERIAL, CONSTANTS=3",
        f"{e_gpa:.1f}, {nu:.2f}, {num_phys_f:.1f}",
        "*DEPVAR",
        "20",
    ])

    if d_by_nid is not None or gp_h_by_elem is not None:
        dmap = d_by_nid or {}
        hmap = gp_h_by_elem or {}
        lines.append("*INITIAL CONDITIONS, TYPE=SOLUTION")
        for eid in sorted(quads):
            conn = quads[eid]
            d_el = sum(float(dmap.get(n, 0.0)) for n in conn) / 4.0
            deg = (1.0 - d_el) ** 2 + k_res
            h1, h2, h3, h4 = (float(hmap.get((eid, gp), 0.0)) for gp in range(1, 5))
            sv = [d_el] * 4 + [h1, h2, h3, h4, h1, h2, h3, h4, d_el, d_el, deg, h1, 0.0, 0.0]
            lines.append(f"{eid:8d}, " + ", ".join(f"{v:14.7e}" for v in sv[:7]))
            lines.append("  " + ", ".join(f"{v:14.7e}" for v in sv[7:15]))
            lines.append("  " + ", ".join(f"{v:14.7e}" for v in sv[15:18]))
        for eid in sorted(tris):
            conn = tris[eid]
            d_el = sum(float(dmap.get(n, 0.0)) for n in conn) / 3.0
            deg = (1.0 - d_el) ** 2 + k_res
            h1 = float(hmap.get((eid, 1), 0.0))
            sv = [d_el, d_el, d_el, 0.0, h1, h1, h1, h1, h1, 0.0, 0.0, 0.0, d_el, d_el, deg, h1, 0.0, 0.0]
            lines.append(f"{eid:8d}, " + ", ".join(f"{v:14.7e}" for v in sv[:7]))
            lines.append("  " + ", ".join(f"{v:14.7e}" for v in sv[7:15]))
            lines.append("  " + ", ".join(f"{v:14.7e}" for v in sv[15:18]))

    # Top boundary pull *EQUATION (DOF 2 -> RP DOF 2)
    for nid in sorted(top_set):
        lines.append("*EQUATION\n2")
        lines.append(f"{nid}, 2, 1.0, {rp_nid}, 2, -1.0")

    # Conforming 2:1 hanging-node *EQUATION constraints
    for mid_nid, dof, na, nb in safe_ties:
        lines.append("*EQUATION\n3")
        lines.append(f"{mid_nid}, {dof}, 1.0, {na}, {dof}, -0.5, {nb}, {dof}, -0.5")

    if step_mode == "HOLD_AND_RIKS":
        lines.append("*AMPLITUDE, NAME=CONST_HOLD\n0.0, 1.0, 1.0, 1.0")
        bc1 = [
            "*BOUNDARY",
            "N_BOTTOM, 2, 2, 0.0",
            "N_PIN, 1, 1, 0.0",
        ]
        if fix_top_u1:
            bc1.append("N_TOP, 1, 1, 0.0")
        bc1.append("N_RP, 1, 1, 0.0")
        lines.extend([
            "*STEP, NAME=Step-1-Hold, NLGEOM=NO, INC=100",
            "*STATIC",
            "1.0, 1.0, 1.0e-8, 1.0",
            *bc1,
            "*BOUNDARY, AMPLITUDE=CONST_HOLD",
            f"N_RP, 2, 2, {u2_step1:.6f}",
            "*RESTART, WRITE, FREQUENCY=1",
            "*OUTPUT, FIELD, FREQUENCY=1",
            "*NODE OUTPUT, NSET=N_RP\nU, RF",
            "*NODE OUTPUT, NSET=N_BOTTOM\nRF",
            "*NODE OUTPUT, NSET=N_PHYS\nU, UR" if include_nodal_phase_output else "*NODE OUTPUT\nU",
            "*ELEMENT OUTPUT, ELSET=umatelem\nS, MISESERI, MISESAVG, EVOL, SDV",
            "*NODE PRINT, FREQ=1, NSET=N_RP\nU2, RF2",
            *(["*NODE PRINT, FREQ=1, NSET=N_PHYS\nU1, U2, UR3"] if include_nodal_phase_output else []),
            "*END STEP",
            "*STEP, NAME=Step-2-Advance, NLGEOM=NO, INC=5000",
            "*STATIC, RIKS",
            "0.002, 1.0, 1.0e-14, 0.02, 1.0",
            "*BOUNDARY, OP=MOD",
            f"N_RP, 2, 2, {u2_step2:.6f}",
            f"*RESTART, WRITE, FREQUENCY={1 if include_nodal_phase_output else 5}",
            f"*OUTPUT, FIELD, FREQUENCY={output_freq_step2}",
            "*NODE OUTPUT, NSET=N_RP\nU, RF",
            "*NODE OUTPUT, NSET=N_BOTTOM\nRF",
            "*NODE OUTPUT, NSET=N_PHYS\nU, UR" if include_nodal_phase_output else "*NODE OUTPUT\nU",
            "*ELEMENT OUTPUT, ELSET=umatelem\nS, MISESERI, MISESAVG, EVOL, SDV",
            "*NODE PRINT, FREQ=1, NSET=N_RP\nU2, RF2",
            *(["*NODE PRINT, FREQ=1, NSET=N_PHYS\nU1, U2, UR3"] if include_nodal_phase_output else []),
            "*END STEP",
        ])
    elif step_mode in ("DONOR_STATIC", "DONOR_STATIC_TO_RIKS"):
        bc1 = [
            "*BOUNDARY",
            "N_BOTTOM, 2, 2, 0.0",
            "N_PIN, 1, 1, 0.0",
        ]
        if fix_top_u1:
            bc1.append("N_TOP, 1, 1, 0.0")
        bc1.extend([
            "N_RP, 1, 1, 0.0",
            f"N_RP, 2, 2, {u2_step1:.6f}",
        ])
        step2_hdr = "*STATIC, RIKS" if step_mode == "DONOR_STATIC_TO_RIKS" else "*STATIC"
        step2_ctrl = (
            "0.002, 1.0, 1.0e-14, 0.02, 1.0"
            if step_mode == "DONOR_STATIC_TO_RIKS"
            else "0.002, 1.0, 1.0e-9, 0.002"
        )
        lines.extend([
            "*STEP, NAME=Step-1, NLGEOM=NO, INC=1000",
            "*STATIC",
            "0.05, 1.0, 1.0e-7, 0.05",
            *bc1,
            "*RESTART, WRITE, FREQUENCY=10",
            "*OUTPUT, FIELD, FREQUENCY=5",
            "*NODE OUTPUT\nU",
            "*NODE OUTPUT, NSET=N_RP\nU, RF",
            "*NODE OUTPUT, NSET=N_BOTTOM\nRF",
            "*ELEMENT OUTPUT, ELSET=umatelem\nMISESERI, MISESAVG, S, EVOL, SDV",
            "*NODE PRINT, FREQ=1, NSET=N_RP\nU2, RF2",
            "*END STEP",
            "*STEP, NAME=Step-2, NLGEOM=NO, INC=5000",
            step2_hdr,
            step2_ctrl,
            "*BOUNDARY, OP=MOD",
            f"N_RP, 2, 2, {u2_step2:.6f}",
            "*RESTART, WRITE, FREQUENCY=10",
            "*OUTPUT, FIELD, FREQUENCY=5",
            "*NODE OUTPUT\nU",
            "*NODE OUTPUT, NSET=N_RP\nU, RF",
            "*NODE OUTPUT, NSET=N_BOTTOM\nRF",
            "*ELEMENT OUTPUT, ELSET=umatelem\nMISESERI, MISESAVG, S, EVOL, SDV",
            "*NODE PRINT, FREQ=1, NSET=N_RP\nU2, RF2",
            "*END STEP",
        ])
    else:
        raise ValueError(f"Unknown step_mode: {step_mode}")

    out_inp.parent.mkdir(parents=True, exist_ok=True)
    out_inp.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    return {
        "n_nodes": nn,
        "n_quads": len(quads),
        "n_tris": len(tris),
        "n_phys": num_phys,
        "n_bottom": len(bottom_nids),
        "n_top": len(top_nids),
        "pin_node": pin_nid,
        "rp_node": rp_nid,
        "n_hanging_equations": len(safe_ties),
        "inp_sha256": sha256_file_lower(out_inp),
    }


def write_exp_v5_pbs(
    pbs_path: Path,
    job_name: str,
    run_dir: str,
    inp_name: str,
    uel_name: str,
    walltime_hours: int,
    reservation_id: str,
    *,
    datacheck: bool,
    solve_job_for_dc: Optional[str] = None,
    emit_verify_datacheck: bool = False,
    expected_inp_sha256: Optional[str] = None,
    expected_uel_sha256: Optional[str] = None,
) -> str:
    dc_flag = "datacheck " if datacheck else ""
    inact_s = 1800 if datacheck else 7200
    wall_s = max(1200, walltime_hours * 3600 - 300)
    abq_job = f"{job_name}_DC" if datacheck else job_name
    stage_dc_copy = ""
    if datacheck and solve_job_for_dc:
        stage_dc_copy = (
            f'if [[ -f "${{ATTEMPT_DIR}}/{abq_job}.dat" ]]; then '
            f'cp -p "${{ATTEMPT_DIR}}/{abq_job}.dat" "${{RUN_DIR}}/{solve_job_for_dc}_DC.dat"; fi'
        )

    lines = [
        "#!/bin/bash",
        f"#PBS -N {abq_job}",
        "#PBS -l select=1:ncpus=1:mem=16gb",
        f"#PBS -l walltime={walltime_hours:02d}:00:00",
        "#PBS -q entry_imfdfkmq",
        "#PBS -j oe",
        "#PBS -r n",
        f"#PBS -o {run_dir}/{pbs_path.stem}.log",
        "#PBS -m abe",
        "#PBS -M pr21vyci@mailserver.tu-freiberg.de",
        "",
        "set -euo pipefail",
        f'RUN_DIR="{run_dir}"',
        'mkdir -p "${RUN_DIR}/attempts"',
        'cd "${RUN_DIR}"',
        'if [[ "$(pwd -P)" =~ ^/home/ ]]; then exit 88; fi',
        f'export JOB_NAME="{abq_job}"',
        'export NOTIFICATION_CONFIG="${NOTIFICATION_CONFIG:-${HOME}/.config/adaptive-remeshing/notifications.env}"',
        'source "${RUN_DIR}/job_notifications.sh"',
        "notification_load_config",
        "notification_install_terminal_trap",
        "notify_start",
        "if ! type module >/dev/null 2>&1; then",
        "    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true",
        "fi",
        "module purge",
        "module load gcc/11.4.0 intel/2024.2.0 abaqus/2023",
        "module load python/gcc/11.4.0/3.11.7",
        "command -v ifort",
        f'ATTEMPT_ID="{abq_job.lower()}_${{PBS_JOBID:-manual}}"',
        'ATTEMPT_DIR="${RUN_DIR}/attempts/${ATTEMPT_ID}"',
        'mkdir -p "${ATTEMPT_DIR}"',
        f'cp -p "${{RUN_DIR}}/{inp_name}" "${{ATTEMPT_DIR}}/{inp_name}"',
        f'cp -p "${{RUN_DIR}}/{uel_name}" "${{ATTEMPT_DIR}}/{uel_name}"',
        'for CF in cb_exec_mode_v3.txt cb_exec_mode_v3.sha256 cb_attempt_auth_v1.txt cb_attempt_auth_v1.sha256 cb_obstacle_v1.txt cb_obstacle_v1.sha256; do',
        '    cp -p "${RUN_DIR}/${CF}" "${ATTEMPT_DIR}/${CF}"',
        "done",
        'cd "${ATTEMPT_DIR}"',
        (
            f'WD_RC=0\n'
            f'python3 "${{RUN_DIR}}/n2_execution_guard.py" run-watchdog '
            f'--work-dir "${{ATTEMPT_DIR}}" '
            f'--stdout-log "${{ATTEMPT_DIR}}/{abq_job}_stdout.log" '
            f'--sta-path "${{ATTEMPT_DIR}}/{abq_job}.sta" '
            f'--inactivity-s {inact_s} --wall-s {wall_s} '
            f'--exec-record "${{ATTEMPT_DIR}}/{abq_job}_exec_record.json" '
            f'--attempt-id "${{ATTEMPT_ID}}" '
            f'--reservation-id "{reservation_id}" '
            f'-- abaqus job={abq_job} input="{inp_name}" user="{uel_name}" cpus=1 memory="16 gb" {dc_flag}interactive || WD_RC=$?'
            if (datacheck and emit_verify_datacheck)
            else
            f'python3 "${{RUN_DIR}}/n2_execution_guard.py" run-watchdog '
            f'--work-dir "${{ATTEMPT_DIR}}" '
            f'--stdout-log "${{ATTEMPT_DIR}}/{abq_job}_stdout.log" '
            f'--sta-path "${{ATTEMPT_DIR}}/{abq_job}.sta" '
            f'--inactivity-s {inact_s} --wall-s {wall_s} '
            f'--exec-record "${{ATTEMPT_DIR}}/{abq_job}_exec_record.json" '
            f'--attempt-id "${{ATTEMPT_ID}}" '
            f'--reservation-id "{reservation_id}" '
            f'-- abaqus job={abq_job} input="{inp_name}" user="{uel_name}" cpus=1 memory="16 gb" {dc_flag}interactive'
        ),
    ]
    if datacheck and emit_verify_datacheck and solve_job_for_dc:
        assert expected_inp_sha256 and expected_uel_sha256, "verify-datacheck requires expected inp and uel sha256"
        lines.extend([
            f'if [[ -f "${{ATTEMPT_DIR}}/{abq_job}_exec_record.json" ]]; then cp -p "${{ATTEMPT_DIR}}/{abq_job}_exec_record.json" "${{RUN_DIR}}/{abq_job}_exec_record.json"; fi',
            stage_dc_copy,
            'if [[ ! -f "${RUN_DIR}/M1_G0_DC_BINDING.json" ]]; then echo "MISSING_M1_G0_DC_BINDING" >&2; exit 89; fi',
            'cp -p "${RUN_DIR}/M1_G0_DC_BINDING.json" "${ATTEMPT_DIR}/M1_G0_DC_BINDING.json"',
            'G0_MAN_SHA="$(python3 -c \'import json,sys; print(str(json.load(open(sys.argv[1],encoding="utf-8"))["manifest_sha256"]).upper())\' "${ATTEMPT_DIR}/M1_G0_DC_BINDING.json")"',
            'VD_RC=0',
            (
                f'python3 "${{RUN_DIR}}/n2_execution_guard.py" verify-datacheck '
                f'--attempt-id "${{ATTEMPT_ID}}" '
                f'--reservation-id "{reservation_id}" '
                f'--attempt-dir "${{ATTEMPT_DIR}}" '
                f'--dc-job "{abq_job}" '
                f'--dc-dat "${{ATTEMPT_DIR}}/{abq_job}.dat" '
                f'--dc-msg "${{ATTEMPT_DIR}}/{abq_job}.msg" '
                f'--dc-stdout "${{ATTEMPT_DIR}}/{abq_job}_stdout.log" '
                f'--attempt-inp "${{ATTEMPT_DIR}}/{inp_name}" '
                f'--attempt-uel "${{ATTEMPT_DIR}}/{uel_name}" '
                f'--manifest-sha256 "${{G0_MAN_SHA}}" '
                f'--exec-record "${{ATTEMPT_DIR}}/{abq_job}_exec_record.json" '
                f'--expected-inp-sha256 "{expected_inp_sha256.upper()}" '
                f'--expected-uel-sha256 "{expected_uel_sha256.upper()}" '
                f'--pbs-job-id "${{PBS_JOBID:-manual}}" '
                f'--binding-json "${{ATTEMPT_DIR}}/M1_G0_DC_BINDING.json" '
                f'--receipt-out "${{ATTEMPT_DIR}}/G0_EXP5_DATACHECK_RECEIPT.json" || VD_RC=$?'
            ),
            'if [[ -f "${ATTEMPT_DIR}/G0_EXP5_DATACHECK_RECEIPT.json" ]]; then cp -p "${ATTEMPT_DIR}/G0_EXP5_DATACHECK_RECEIPT.json" "${RUN_DIR}/G0_EXP5_DATACHECK_RECEIPT.json"; fi',
            'if [[ "${WD_RC}" -ne 0 ]]; then exit "${WD_RC}"; fi',
            'if [[ "${VD_RC}" -ne 0 ]]; then exit "${VD_RC}"; fi',
        ])
    elif stage_dc_copy:
        lines.append(stage_dc_copy)
    lines.extend([f'echo "{abq_job}_FINISHED"', ""])
    pbs_path.write_bytes("\n".join(lines).encode("utf-8"))
    return sha256_file_lower(pbs_path)


def build_package_manifests(
    pkg_dir: Path,
    job_name: str,
    remote_run_dir: str,
    inp_path: Path,
    uel_path: Path,
    solve_walltime_hours: int,
    purpose: str,
    acceptance: str,
    contract_summary: Dict[str, Any],
    extra_meta: Dict[str, Any],
) -> Dict[str, Any]:
    """Copy helpers and emit paired DATACHECK_BOOTSTRAP + SOLVE Mode-1 manifests."""
    pkg_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO_ROOT / NOTIF_SH_REL, pkg_dir / "job_notifications.sh")
    shutil.copy2(REPO_ROOT / GUARD_PY_REL, pkg_dir / "n2_execution_guard.py")
    shutil.copy2(uel_path, pkg_dir / uel_path.name)

    dc_pbs = pkg_dir / f"submit_{job_name}_DC.pbs"
    sv_pbs = pkg_dir / f"submit_{job_name}.pbs"
    write_exp_v5_pbs(
        dc_pbs,
        job_name,
        remote_run_dir,
        inp_path.name,
        uel_path.name,
        walltime_hours=1,
        reservation_id=f"RES-{job_name}-DC",
        datacheck=True,
        solve_job_for_dc=job_name,
    )
    write_exp_v5_pbs(
        sv_pbs,
        job_name,
        remote_run_dir,
        inp_path.name,
        uel_path.name,
        walltime_hours=solve_walltime_hours,
        reservation_id=f"RES-{job_name}-SOLVE",
        datacheck=False,
    )

    common_files = {
        inp_path.name: sha256_file_lower(inp_path),
        uel_path.name: sha256_file_lower(uel_path),
        "job_notifications.sh": sha256_file_lower(pkg_dir / "job_notifications.sh"),
        "n2_execution_guard.py": sha256_file_lower(pkg_dir / "n2_execution_guard.py"),
    }
    common_files.update(contract_summary["contract_files"])

    out_manifests = {}
    for kind, pbs_p, wt, j_id in [
        ("dc", dc_pbs, 1, f"{job_name}_DC"),
        ("solve", sv_pbs, solve_walltime_hours, job_name),
    ]:
        files = dict(common_files)
        files[pbs_p.name] = sha256_file_lower(pbs_p)
        cmd = (
            f'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 '
            f'-RemoteCommand "qsub -q entry_imfdfkmq {remote_run_dir}/{pbs_p.name}"'
        )
        cmd_sha = sha256_str_lower(" ".join(cmd.strip().split()))
        man = {
            "adapter": "mode1-qualified-batch-v2",
            "batch_name": f"M1_{j_id.removeprefix('PK_')}",
            "scientific_scope": "MODE1",
            "technical_stage": "C1-2",
            "remote_run_dir": remote_run_dir,
            "max_submissions": 1,
            "automatic_retry": False,
            "purpose": f"[{kind.upper()}] {purpose}",
            "acceptance": acceptance,
            "files": files,
            "jobs": [
                {
                    "id": j_id,
                    "job_kind": "DATACHECK_BOOTSTRAP" if kind == "dc" else "SOLVE",
                    "execution_mode": "DATACHECK" if kind == "dc" else "SOLVE",
                    "datacheck": f"{job_name}_DC.dat",
                    "input": inp_path.name,
                    "user_subroutine": uel_path.name,
                    "pbs": pbs_p.name,
                    "command": cmd,
                    "command_sha256": cmd_sha,
                    "cpus": 1,
                    "memory_gb": 16,
                    "walltime_hours": wt,
                    "queue": "entry_imfdfkmq",
                    "execution": "single-rank serial",
                    "mpi": False,
                    "smp": False,
                    "depends_on": [],
                    "max_submissions": 1,
                    "purpose": f"[{kind.upper()}] {purpose}",
                }
            ],
            "uel_source": EXP_V5_REL,
            "uel_sha256_upper": EXP_V5_SHA256,
            "uel_anchor_sha256": EXP_V5_ANCHOR,
            "contract_summary": contract_summary,
        }
        man.update(extra_meta)
        mpath = pkg_dir / f"M1_{j_id.removeprefix('PK_')}_MANIFEST.json"
        mpath.write_text(json.dumps(man, indent=2) + "\n", encoding="utf-8")
        out_manifests[kind] = {
            "manifest": str(mpath.relative_to(REPO_ROOT)).replace("\\", "/"),
            "manifest_sha256": sha256_file_lower(mpath),
            "pbs": pbs_p.name,
            "pbs_sha256": files[pbs_p.name],
            "command_sha256": cmd_sha,
        }
    return out_manifests


def _extract_boundary_sets(
    nodes: Dict[int, Tuple[float, float]],
    height: float = 1.0,
) -> Tuple[List[int], List[int], int]:
    bot: List[int] = []
    top: List[int] = []
    pin = None
    min_bx = 1.0e9
    for nid, (x, y) in nodes.items():
        if abs(y) < 1.0e-5:
            bot.append(nid)
            if x < min_bx:
                min_bx = x
                pin = nid
        if abs(y - height) < 1.0e-5:
            top.append(nid)
    if pin is None or not bot or not top:
        raise RuntimeError(f"Incomplete boundaries: bot={len(bot)}, top={len(top)}, pin={pin}")
    return sorted(bot), sorted(top), pin


def build_g0_hanging_patch(uel_path: Path) -> Dict[str, Any]:
    """Gate G0: 2:1 balanced 4->10-el patch with hanging *EQUATION (1,2,3), DOF-3 UR output, and separated DC/SOLVE packages."""
    c_nodes = {
        1: (0.0, 0.0), 2: (0.5, 0.0), 3: (1.0, 0.0),
        4: (0.0, 0.5), 5: (0.5, 0.5), 6: (1.0, 0.5),
        7: (0.0, 1.0), 8: (0.5, 1.0), 9: (1.0, 1.0),
    }
    c_quads = {
        1: [1, 2, 5, 4],
        2: [2, 3, 6, 5],
        3: [4, 5, 8, 7],
        4: [5, 6, 9, 8],
    }
    d_nodal = {1: 0.50, 2: 0.50, 3: 0.0, 4: 0.50, 5: 0.50, 6: 0.0, 7: 0.0, 8: 0.0, 9: 0.0}
    u_nodal = {n: (0.0, 0.002 * xy[1]) for n, xy in c_nodes.items()}
    gp_h = {(eid, gp): (0.25 if eid <= 2 else 0.0) for eid in range(1, 5) for gp in range(1, 5)}
    bot, top, pin = _extract_boundary_sets(c_nodes, 1.0)

    ref = refiner.refine_donor_space_conforming_2to1(
        c_nodes, c_quads, {},
        marked_eids={1, 2},
        d_by_nid=d_nodal,
        u_by_nid=u_nodal,
        lb_by_nid=d_nodal,
        gp_h_by_elem=gp_h,
        top_nids=set(top),
        bottom_nids=set(bot),
        pin_nids={pin},
        elem_levels={eid: 0 for eid in c_quads},
        slit_y=None,
    )
    cert = refiner.certify_hierarchical_continuum_preservation(c_nodes, c_quads, {}, d_nodal, ref)
    assert cert["status"] == "CERTIFIED" and cert["certified_area_fraction"] == 1.0

    r_bot, r_top, r_pin = _extract_boundary_sets(ref["nodes"], 1.0)
    root_dir = OUT_PKG_ROOT / "G0_exp5_hanging_patch_q1"
    if root_dir.exists():
        shutil.rmtree(root_dir)
    root_dir.mkdir(parents=True, exist_ok=True)

    base_job = "PK_EXP5_PATCH_EQ_Q1"
    ref_json_path = HERE / "g0_patch_reference.json"
    ref_summary = json.loads(ref_json_path.read_text(encoding="utf-8")) if ref_json_path.is_file() else {}

    role_specs = [
        {
            "role": "dc",
            "dir": root_dir / "dc",
            "job_id": f"{base_job}_DC",
            "job_kind": "DATACHECK",
            "exec_mode": "DATACHECK",
            "stage": 1,
            "stage_kind": "HOLD_DATACHECK",
            "contract_id": "EXP_V5_G0_PATCH_DC_EXACT_BINDING_V1",
            "operation_id": "G0_EXP5_HANGING_PATCH_Q1_DC",
            "attempt_id": "G0-EXP5-PATCH-DC-0001",
            "auth_id": "G0-EXP5-PATCH-DC-AUTH-0001",
            "res_id": "RES-M1G0-EXP5-PATCH-DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_dc",
            "pbs_name": f"submit_{base_job}_DC.pbs",
            "manifest_name": "M1_EXP5_PATCH_EQ_Q1_DC_MANIFEST.json",
            "datacheck": True,
            "depends_on": [],
            "criteria": [
                "AC-G0-1: Separate Stage-1 datacheck Exit 0 & ANALYSIS DATACHECK COMPLETE with EXP_V5 457CBAA0",
                "AC-G0-2: Distinct cb_exec_mode_v3 / cb_attempt_auth_v1 / cb_obstacle_v1 bound to PK_EXP5_PATCH_EQ_Q1_DC",
                "AC-G0-3: Validate *NODE OUTPUT U, UR + *NODE PRINT UR3 + FREQUENCY=1 + *RESTART, WRITE",
            ],
        },
        {
            "role": "solve",
            "dir": root_dir / "solve",
            "job_id": base_job,
            "job_kind": "SOLVE",
            "exec_mode": "SOLVE",
            "stage": 2,
            "stage_kind": "PATCH_SOLVE",
            "contract_id": "EXP_V5_G0_PATCH_SOLVE_EXACT_BINDING_V1",
            "operation_id": "G0_EXP5_HANGING_PATCH_Q1_SOLVE",
            "attempt_id": "G0-EXP5-PATCH-SOLVE-0001",
            "auth_id": "G0-EXP5-PATCH-SOLVE-AUTH-0001",
            "res_id": "RES-M1G0-EXP5-PATCH-SOLVE-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_solve",
            "pbs_name": f"submit_{base_job}.pbs",
            "manifest_name": "M1_EXP5_PATCH_EQ_Q1_MANIFEST.json",
            "datacheck": False,
            "depends_on": [],
            "criteria": [
                "AC-G0-4: Stage-2 SOLVE Exit 0 after verified Stage-1 PK_EXP5_PATCH_EQ_Q1_DC acceptance",
                "AC-G0-5: KINC=1 degraded RF2 within +/-1% of analytical reference 0.242812 kN (vs uncracked 0.485744 kN)",
                "AC-G0-6: Every accepted increment (FREQ=1) verifies 0<=UR3<=1, min_dd>=-1e-7, D_LB_N obstacle, hanging *EQUATION parity",
            ],
        },
    ]

    manifests_out: Dict[str, Any] = {}
    dstats: Dict[str, Any] = {}
    dc_man_sha = None
    for rs in role_specs:
        rdir: Path = rs["dir"]
        rdir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / NOTIF_SH_REL, rdir / "job_notifications.sh")
        shutil.copy2(REPO_ROOT / GUARD_PY_REL, rdir / "n2_execution_guard.py")
        shutil.copy2(uel_path, rdir / uel_path.name)

        inp = rdir / f"{base_job}.inp"
        dstats = write_3layer_exp_v5_deck(
            inp, ref["nodes"], ref["quads"], ref["tris"],
            bottom_nids=r_bot, top_nids=r_top, pin_nid=r_pin,
            rp_coords=(0.5, 1.0), l0_mm=0.05, gc_kn_mm=0.0027,
            fix_top_u1=True, hanging_ties=ref["hanging_ties"],
            d_by_nid=ref["d_by_nid"], gp_h_by_elem=ref["gp_h_by_elem"],
            step_mode="HOLD_AND_RIKS", u2_step1=0.0020, u2_step2=0.0080, job_label=base_job,
            include_nodal_phase_output=True, output_freq_step2=1,
        )
        csum = write_exp_v5_contract_files(
            rdir, rs["job_id"], dstats["inp_sha256"].upper(),
            ref["nodes"], ref["quads"], ref["tris"], ref["lb_by_nid"],
            campaign_id="CROSSBENCH_EXP_V5_G0",
            operation_id=rs["operation_id"],
            attempt_id=rs["attempt_id"],
            auth_id=rs["auth_id"],
        )
        pbs_p = rdir / rs["pbs_name"]
        write_exp_v5_pbs(
            pbs_p, base_job, rs["run_dir"], inp.name, uel_path.name,
            walltime_hours=1, reservation_id=rs["res_id"], datacheck=rs["datacheck"],
            solve_job_for_dc=(base_job if rs["datacheck"] else None),
            emit_verify_datacheck=bool(rs["datacheck"]),
            expected_inp_sha256=dstats["inp_sha256"].upper(),
            expected_uel_sha256=EXP_V5_SHA256,
        )
        files = {
            inp.name: sha256_file_lower(inp),
            uel_path.name: sha256_file_lower(rdir / uel_path.name),
            "job_notifications.sh": sha256_file_lower(rdir / "job_notifications.sh"),
            "n2_execution_guard.py": sha256_file_lower(rdir / "n2_execution_guard.py"),
            pbs_p.name: sha256_file_lower(pbs_p),
        }
        files.update(csum["contract_files"])
        cmd = (
            f'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 '
            f'-RemoteCommand "qsub -q entry_imfdfkmq {rs["run_dir"]}/{pbs_p.name}"'
        )
        cmd_sha = sha256_str_lower(" ".join(cmd.strip().split()))
        man: Dict[str, Any] = {
            "adapter": "mode1-exp-v5-g0-patch-v1",
            "batch_name": f"M1_{rs['job_id'].removeprefix('PK_')}",
            "scientific_scope": "MODE1",
            "technical_stage": "G0_EXP5_PATCH_EQ_Q1_QUALIFICATION",
            "campaign_id": "CROSSBENCH_EXP_V5_G0",
            "operation_id": rs["operation_id"],
            "g0_qualification_contract": rs["contract_id"],
            "stage": rs["stage"],
            "stage_kind": rs["stage_kind"],
            "stage_job_name": rs["job_id"],
            "remote_run_dir": rs["run_dir"],
            "max_submissions": 1,
            "automatic_retry": False,
            "purpose": f"Gate G0 [{rs['role'].upper()}]: EXP_V5 (457CBAA0) 2:1 FIX-13 hanging *EQUATION + nonzero d_lb=0.50 patch",
            "acceptance": "; ".join(rs["criteria"]),
            "acceptance_criteria": rs["criteria"],
            "uel_source": EXP_V5_REL,
            "uel_sha256": EXP_V5_SHA256,
            "uel_content_anchor_sha256": EXP_V5_ANCHOR,
            "launched_deck_sha256": dstats["inp_sha256"].upper(),
            "canonical_mesh_sha256": csum["mesh_sha256"],
            "nphys": dstats["n_phys"],
            "nnode": dstats["n_nodes"],
            "schema": "A6CBSTATE_v3",
            "marker_bytes": 4,
            "attempt_id": rs["attempt_id"],
            "auth_id": rs["auth_id"],
            "reservation_id": rs["res_id"],
            "analytical_kinc1_reference": ref_summary,
            "contract_summary": csum,
            "files": files,
            "jobs": [
                {
                    "id": rs["job_id"],
                    "job_kind": rs["job_kind"],
                    "execution_mode": rs["exec_mode"],
                    "datacheck": f"{base_job}_DC.dat",
                    "input": inp.name,
                    "user_subroutine": uel_path.name,
                    "pbs": pbs_p.name,
                    "command": cmd,
                    "command_sha256": cmd_sha,
                    "cpus": 1,
                    "memory_gb": 16,
                    "walltime_hours": 1,
                    "queue": "entry_imfdfkmq",
                    "execution": "single-rank serial",
                    "mpi": False,
                    "smp": False,
                    "depends_on": rs["depends_on"],
                    "max_submissions": 1,
                    "purpose": f"Gate G0 [{rs['role'].upper()}]: {rs['job_id']}",
                }
            ],
        }
        if rs["role"] == "solve":
            man["predecessor_dc_job_id"] = f"{base_job}_DC"
            man["predecessor_dc_manifest_sha256"] = dc_man_sha
        mpath = rdir / rs["manifest_name"]
        mpath.write_text(json.dumps(man, indent=2) + "\n", encoding="utf-8")
        msha = sha256_file_lower(mpath)
        if rs["role"] == "dc":
            dc_man_sha = msha
        manifests_out[rs["role"]] = {
            "manifest": str(mpath.relative_to(REPO_ROOT)).replace("\\", "/"),
            "manifest_sha256": msha,
            "pbs": pbs_p.name,
            "pbs_sha256": files[pbs_p.name],
            "command_sha256": cmd_sha,
            "job_id": rs["job_id"],
            "run_dir": rs["run_dir"],
            "attempt_id": rs["attempt_id"],
            "auth_id": rs["auth_id"],
            "reservation_id": rs["res_id"],
        }

    return {
        "package_id": "G0_exp5_hanging_patch_q1",
        "job": base_job,
        "pkg_dir": str(root_dir.relative_to(REPO_ROOT)).replace("\\", "/"),
        "deck_stats": dstats,
        "manifests": manifests_out,
    }


def build_donor_package_from_coarse(
    pkg_id: str,
    job: str,
    source_inp_rel: str,
    remote_run_dir: str,
    l0_mm: float,
    step_mode: str,
    u2_step1: float,
    u2_step2: float,
    walltime_h: int,
    uel_path: Path,
    priority: str,
    purpose: str,
    acceptance: str,
    *,
    fix_top_u1: bool = True,
) -> Dict[str, Any]:
    mesh = sba.load_physical_mesh(REPO_ROOT / source_inp_rel)
    nodes, quads, tris = mesh["nodes"], mesh["quads"], mesh["tris"]
    bot, top, pin = _extract_boundary_sets(nodes, 1.0)
    pkg_dir = OUT_PKG_ROOT / pkg_id
    inp = pkg_dir / f"{job}.inp"
    dstats = write_3layer_exp_v5_deck(
        inp, nodes, quads, tris,
        bottom_nids=bot, top_nids=top, pin_nid=pin,
        rp_coords=(0.5, 1.0), l0_mm=l0_mm, gc_kn_mm=0.0027,
        fix_top_u1=fix_top_u1, hanging_ties=None,
        d_by_nid=None, gp_h_by_elem=None,
        step_mode=step_mode, u2_step1=u2_step1, u2_step2=u2_step2, job_label=job,
    )
    zero_lb = {nid: 0.0 for nid in nodes}
    csum = write_exp_v5_contract_files(
        pkg_dir, job, dstats["inp_sha256"].upper(),
        nodes, quads, tris, zero_lb,
        campaign_id=f"CROSSBENCH_EXP_V5_{priority}",
        operation_id=job,
    )
    mans = build_package_manifests(
        pkg_dir, job, remote_run_dir, inp, uel_path, walltime_h,
        purpose, acceptance, csum,
        {"priority": priority, "source_mesh_inp": source_inp_rel, "execution_class": "STRICT_EXP_V5_BASELINE_DONOR", "deck_stats": dstats},
    )
    return {"package_id": pkg_id, "job": job, "pkg_dir": str(pkg_dir.relative_to(REPO_ROOT)).replace("\\", "/"), "deck_stats": dstats, "manifests": mans}


def build_c1_c01_fix13_template(uel_path: Path) -> Dict[str, Any]:
    """Offline FIX-13 refined C01 deck prototype on Case 1 (template until C00 EXP_V5 donor lands)."""
    donor_json = V1_REG / "c1_1429164_c00_donor.json"
    raw = json.loads(donor_json.read_text(encoding="utf-8"))
    nodes = {int(k): (float(v[0]), float(v[1])) for k, v in raw["nodes"].items()}
    quads = {int(k): [int(x) for x in v] for k, v in raw["quads"].items()}
    tris = {int(k): [int(x) for x in v] for k, v in raw["tris"].items()}
    u_nodal = {int(k): (float(v[0]), float(v[1])) for k, v in raw["u_nodal"].items()}
    gp_d = {(int(k.split("_")[0]), int(k.split("_")[1])): float(v) for k, v in raw["gp_d"].items()}
    gp_h = {(int(k.split("_")[0]), int(k.split("_")[1])): max(0.0, float(v)) for k, v in raw["gp_h"].items()}
    # Clipped preview ONLY for template geometry verification (strictly non-executable!)
    d_raw = sba.gp_damage_to_nodal({"nodes": nodes, "quads": quads, "tris": tris}, gp_d)
    d_clip = {nid: min(1.0, max(0.0, float(v))) for nid, v in d_raw.items()}
    marked = refiner.select_causal_refinement_eids(nodes, quads, tris, d_clip, gp_h, d_thresh=0.15, halo_rings=1)
    bot, top, pin = _extract_boundary_sets(nodes, 1.0)
    ref = refiner.refine_donor_space_conforming_2to1(
        nodes, quads, tris, marked,
        d_by_nid=d_clip, u_by_nid=u_nodal, lb_by_nid=d_clip, gp_h_by_elem=gp_h,
        top_nids=set(top), bottom_nids=set(bot), pin_nids={pin},
        elem_levels={eid: 0 for eid in {**quads, **tris}}, slit_y=0.5, slit_a0=0.5,
    )
    cert = refiner.certify_hierarchical_continuum_preservation(nodes, quads, tris, d_clip, ref)
    assert cert["certified_area_fraction"] == 1.0

    r_bot, r_top, r_pin = _extract_boundary_sets(ref["nodes"], 1.0)
    pkg_dir = OUT_PKG_ROOT / "P0_case1_c01_fix13_template"
    job = "PK_C1_C01_EXP5_FIX13_TEMPLATE"
    inp = pkg_dir / f"{job}.inp"
    dstats = write_3layer_exp_v5_deck(
        inp, ref["nodes"], ref["quads"], ref["tris"],
        bottom_nids=r_bot, top_nids=r_top, pin_nid=r_pin,
        rp_coords=(0.5, 1.0), l0_mm=0.0075, gc_kn_mm=0.0027,
        fix_top_u1=True, hanging_ties=ref["hanging_ties"],
        d_by_nid=ref["d_by_nid"], gp_h_by_elem=ref["gp_h_by_elem"],
        step_mode="HOLD_AND_RIKS", u2_step1=0.0090, u2_step2=0.0110, job_label=job,
    )
    csum = write_exp_v5_contract_files(
        pkg_dir, job, dstats["inp_sha256"].upper(),
        ref["nodes"], ref["quads"], ref["tris"], ref["lb_by_nid"],
        campaign_id="CROSSBENCH_EXP_V5_P0_TEMPLATE",
        operation_id=job,
    )
    # Explicitly write TEMPLATE metadata without creating an executable manifest until fresh C00 EXP_V5 donor exists!
    meta = {
        "package_id": "P0_case1_c01_fix13_template",
        "status": "OFFLINE_TEMPLATE_ONLY__REQUIRES_AUTHENTIC_PK_C1_C00_EXP5_DONOR",
        "executable_manifest_generated": False,
        "donor_preview_source": "c1_1429164_c00_donor.json (CE8D5EDC clipped preview - NOT admissible for native run)",
        "continuum_cert": cert,
        "refinement_stats": ref["stats"],
        "deck_stats": dstats,
        "contract_summary": csum,
    }
    (pkg_dir / "TEMPLATE_METADATA.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return meta


def main() -> None:
    uel_path = verify_pinned_exp_v5()
    summary: Dict[str, Any] = {
        "uel_rel": EXP_V5_REL,
        "uel_sha256": EXP_V5_SHA256,
        "uel_anchor": EXP_V5_ANCHOR,
        "packages": {},
    }
    summary["packages"]["G0"] = build_g0_hanging_patch(uel_path)
    summary["packages"]["P0_C1_C00"] = build_donor_package_from_coarse(
        pkg_id="P0_case1_c00_exp5_donor",
        job="PK_C1_C00_EXP5_DONOR",
        source_inp_rel="models/pandey_kumar_mode1/291_method_c_case1/PK_METHOD_C_CASE1_COARSE_JOB1.inp",
        remote_run_dir="/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5_donor",
        l0_mm=0.0075,
        step_mode="DONOR_STATIC",
        u2_step1=0.0050,
        u2_step2=0.0100,
        walltime_h=2,
        uel_path=uel_path,
        priority="P0_CASE1",
        purpose="P0 Case 1 admissible C00 donor under EXP_V5 (457CBAA0) on 2,906-el open-slit mesh (u2=0->0.0100 mm)",
        acceptance="Exit 0, RL_ARMED=0, 0<=d<=1 (d_min>=-1e-7), zero GP healing (min_dd>=-1e-7), authentic full-field donor & restart checkpoints for C01 FIX-13",
        fix_top_u1=True,
    )
    summary["packages"]["P0_C1_C01_TEMPLATE"] = {
        "package_id": "P0_case1_c01_fix13_template",
        "status": build_c1_c01_fix13_template(uel_path)["status"],
        "deck_stats": json.loads((OUT_PKG_ROOT / "P0_case1_c01_fix13_template" / "TEMPLATE_METADATA.json").read_text())["deck_stats"],
    }
    summary["packages"]["P1_C2_C00"] = build_donor_package_from_coarse(
        pkg_id="P1_case2_c00_exp5_donor",
        job="PK_C2_C00_EXP5_DONOR",
        source_inp_rel="models/pandey_kumar_mode1/292_method_c_case2/PK_METHOD_C_CASE2_COARSE_JOB1.inp",
        remote_run_dir="/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5_donor",
        l0_mm=0.0075,
        step_mode="DONOR_STATIC_TO_RIKS",
        u2_step1=0.0050,
        u2_step2=0.0100,
        walltime_h=4,
        uel_path=uel_path,
        priority="P1_CASE2",
        purpose="P1 Case 2 admissible C00 EXP_V5 (457CBAA0) RIKS donor closing historical healing & d_max>1 overshoot (2,906-el off-axis hole)",
        acceptance="Exit 0 or complete fracture past snap-back, 0<=d<=1, zero GP healing (min_dd>=-1e-7), restart parity check, gated on P0 Case 1",
        fix_top_u1=True,
    )
    summary["packages"]["P2_C4_FIVEHOLE"] = build_donor_package_from_coarse(
        pkg_id="P2_case4_exp5_fivehole",
        job="PK_C4_EXP5_FIVEHOLE_T1",
        source_inp_rel="models/pandey_kumar_mode1/334_crossbench_committed_obstacle_v1/PK_C4_COMMITTED_EXT_T1.inp",
        remote_run_dir="/scratchtemp/pr21vyci/runs/mode1_c4_exp5_fivehole",
        l0_mm=0.0080,
        step_mode="DONOR_STATIC_TO_RIKS",
        u2_step1=0.0050,
        u2_step2=0.0105,
        walltime_h=4,
        uel_path=uel_path,
        priority="P2_CASE4",
        purpose="P2 Case 4 13,163-el five-hole specimen under EXP_V5 (457CBAA0, DEF-04 + committed obstacle) + Step-2 RIKS to sever h1-h2 fourth ligament",
        acceptance="Pass 1429163 Inc 372 barrier, sever all 4 ligaments (h3-h4, h4-h5, h2-h3, h1-h2) from authentic connectivity, >98% RF2 drop, 0<=d<=1, min_dd>=-1e-7",
        fix_top_u1=False,
    )
    (OUT_PKG_ROOT / "PACKAGE_BUILD_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("BUILT_ALL_EXP_V5_PACKAGES_OK")


if __name__ == "__main__":
    main()
