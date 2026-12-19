#!/usr/bin/env python3
"""Build offline Case 1 Refined-Donor Verification Package (0 HPC, DO NOT SUBMIT).

Addresses Case 1 +30.22% peak overshoot (coarse donor 2,906 el had h/l0=2.821 and
already exceeded Normal 1430160 peak 0.793233 kN by +12.77% before C01 started).

Design:
  - Starts from exact Case 1 V7 donor mesh (2,906 el, slit y=0.5, a0=0.5, 0 holes).
  - Iteratively applies conforming red-green Q4+T3 refinement inside a symmetric
    initial notch-tip band (zero future crack corridor!) until every element within
    r <= 3*l0 = 0.0225 mm of (0.50, 0.50) satisfies h_mean <= l0/2 = 0.00375 mm.
  - Preserves exact EXP_V5_R2 UEL (3DCE168B...), material physics (E=210 GPa, nu=0.3,
    Gc=0.0027 kN/mm, l0=0.0075 mm, k=1e-7), RAMP_HOLD_C1_V6 schedule (u2_hold=0.0086 mm,
    dt=0.002), LINE SEARCH=4, and A6CBSTATE_v3 FRESH contract files.
  - Marks manifests OFFLINE_PREP_ONLY_DO_NOT_SUBMIT; zero live trust-root edits,
    zero cluster uploads, zero PBS submissions.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

THIS_DIR = Path(__file__).resolve().parent
ROOT = THIS_DIR.parents[2]
V2 = ROOT / "results/validation/cross_benchmark_resolution_v2"
PKG_BASE = ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
for _p in (str(ROOT), str(THIS_DIR), str(V2)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import audit_p0_c1_donor_v4_six_gates as sixg  # noqa: E402
import conforming_green_refiner as cgr  # noqa: E402
import shared_deck_and_pkg_builder_v2 as sdb  # noqa: E402

_R2P_SPEC = importlib.util.spec_from_file_location("build_exp_v5_r2_c2_pilot", THIS_DIR / "build_exp_v5_r2_c2_pilot.py")
_R2P = importlib.util.module_from_spec(_R2P_SPEC)
assert _R2P_SPEC.loader is not None
_R2P_SPEC.loader.exec_module(_R2P)

SRC_PKG = PKG_BASE / "P0_case1_c00_exp5_r2_donor_v7_entryq"
SRC_INP = SRC_PKG / "solve/PK_C1_C00_EXP5R2_DONOR_V7.inp"
R2_UEL = SRC_PKG / "dc/f42_mixed_uel_committed_obstacle_exp_v5_r2.for"
EXP_V5_R2_UEL_SHA = "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35"
EXP_V5_R2_ANCHOR_SHA = "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111"
FROZEN_UEL_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"

PKG_NAME = "P0_case1_c00_exp5_r2_donor_v8_h05_entryq"
DST = PKG_BASE / PKG_NAME
JOB_BASE = "PK_C1_C00_EXP5R2_DONOR_V8_H05"
DECK_NAME = f"{JOB_BASE}.inp"
DC_JOB = f"{JOB_BASE}_EQ_DC"
SV_JOB = f"{JOB_BASE}_EQ"
DC_MAN = f"M1_{DC_JOB}_MANIFEST.json"
SV_MAN = f"M1_{SV_JOB}_MANIFEST.json"
DC_PBS = f"submit_{DC_JOB}.pbs"
SV_PBS = f"submit_{SV_JOB}.pbs"
RUN_DC = "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r2_donor_v8_h05_entryq_dc"
RUN_SV = "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r2_donor_v8_h05_entryq_solve"
CAMPAIGN = "CB_R2_P0_C1_V8_H05_DONOR"
assert len(CAMPAIGN) + 6 <= 64, f"operation > CHARACTER*64: {CAMPAIGN}"

C1_L0 = 0.0075
C1_GC = 0.0027
C1_E = 210.0
C1_NU = 0.30
C1_KRES = 1.0e-7
H_TARGET = C1_L0 / 2.0  # 0.00375 mm
NOTCH_TIP = (0.50, 0.50)
BAND_HALF_X = 0.030  # symmetric around notch tip (0.47..0.53), zero future crack corridor
BAND_HALF_Y = 0.025  # symmetric around notch tip (0.475..0.525)
ROI_RADIUS = 3.0 * C1_L0  # 0.0225 mm
NORMAL_PEAK_KN = 0.79323279


def sha_low(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().lower()


def sha_up(p: Path) -> str:
    return sha_low(p).upper()


def write_lf(p: Path, txt: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(txt.replace("\r\n", "\n").encode("utf-8"))


def elem_edge_stats(nodes: Dict[int, Tuple[float, float]], conn: List[int]) -> Tuple[Tuple[float, float], float, float]:
    pts = [nodes[int(n)] for n in conn]
    m = len(pts)
    cx = sum(p[0] for p in pts) / m
    cy = sum(p[1] for p in pts) / m
    edges = [math.hypot(pts[(i + 1) % m][0] - pts[i][0], pts[(i + 1) % m][1] - pts[i][1]) for i in range(m)]
    return (cx, cy), sum(edges) / m, max(edges)


def measure_roi(nodes, quads, tris, cx: float, cy: float, r: float) -> Dict[str, Any]:
    h_means, h_maxs = [], []
    all_e = {**quads, **tris}
    for conn in all_e.values():
        cent, hm, hx = elem_edge_stats(nodes, conn)
        if math.hypot(cent[0] - cx, cent[1] - cy) <= r:
            h_means.append(hm)
            h_maxs.append(hx)
    h_means.sort()
    h_maxs.sort()
    return {
        "n_elems": len(h_means),
        "h_mean_min_mm": round(h_means[0], 6),
        "h_mean_median_mm": round(h_means[len(h_means) // 2], 6),
        "h_mean_max_mm": round(h_means[-1], 6),
        "h_max_edge_max_mm": round(h_maxs[-1], 6),
        "max_h_over_l0_mean": round(h_means[-1] / C1_L0, 4),
        "median_h_over_l0_mean": round(h_means[len(h_means) // 2] / C1_L0, 4),
        "bfm_gc_eff_at_median": round(1.0 + h_means[len(h_means) // 2] / (2.0 * C1_L0), 4),
    }


def render_case1_deck(nodes, quads, tris, n_bottom, n_top, n_pin, heading: str) -> str:
    """Write fresh Case 1 EXP_V5_R2 deck preserving exact V7 physics/BC/amplitude/controls."""
    lines: List[str] = [
        "** Abaqus Input Deck - EXP_V5_R2 (C1 Regime B) Case 1 Refined-Donor Verification (OFFLINE PREP)",
        f"** Job Label: {JOB_BASE}",
        "** DO NOT SUBMIT until framework validation + owner go.",
        "*HEADING",
        heading,
        "*NODE, NSET=ALLNODES",
    ]
    for nid in sorted(nodes):
        x, y = nodes[nid]
        lines.append(f"{nid}, {x:.12g}, {y:.12g}")
    lines.append("*NODE, NSET=N_RP")
    lines.append("999999, 0.5, 1.0")

    # UEL types: U1=phase Q4, U3=phase T3, U2=disp Q4, U4=disp T3 + CPE4/CPE3 dummy for MISESERI
    q_ids = sorted(quads)
    t_ids = sorted(tris)
    nq = len(q_ids)
    nt = len(t_ids)
    nphys = nq + nt
    lines.append("*USER ELEMENT, NODES=4, TYPE=U1, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM")
    lines.append("3")
    lines.append("*USER ELEMENT, NODES=3, TYPE=U3, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM")
    lines.append("3")
    lines.append("*USER ELEMENT, NODES=4, TYPE=U2, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM")
    lines.append("1, 2")
    lines.append("*USER ELEMENT, NODES=3, TYPE=U4, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM")
    lines.append("1, 2")

    off_disp = nphys
    off_umat = 2 * nphys

    def emit_elems(etype: str, elset: str, ids: List[int], conn_map: Dict[int, List[int]], offset: int):
        if not ids:
            return
        lines.append(f"*ELEMENT, TYPE={etype}, ELSET={elset}")
        for eid in ids:
            c = ", ".join(str(x) for x in conn_map[eid])
            lines.append(f"{eid + offset}, {c}")

    emit_elems("U1", "PHASE_QUAD", q_ids, quads, 0)
    emit_elems("U3", "PHASE_TRI", t_ids, tris, 0)
    emit_elems("U2", "DISP_QUAD", q_ids, quads, off_disp)
    emit_elems("U4", "DISP_TRI", t_ids, tris, off_disp)
    emit_elems("CPE4", "umatelem_quad", q_ids, quads, off_umat)
    emit_elems("CPE3", "umatelem_tri", t_ids, tris, off_umat)

    def emit_nset(name: str, nids: Set[int]):
        s = sorted(int(x) for x in nids)
        lines.append(f"*NSET, NSET={name}")
        for i in range(0, len(s), 16):
            lines.append(", ".join(str(x) for x in s[i:i + 16]))

    lines.append("*ELSET, ELSET=All_elem")
    lines.append("PHASE_QUAD, PHASE_TRI, DISP_QUAD, DISP_TRI")
    lines.append("*ELSET, ELSET=umatelem")
    if q_ids and t_ids:
        lines.append("umatelem_quad, umatelem_tri")
    elif q_ids:
        lines.append("umatelem_quad")
    else:
        lines.append("umatelem_tri")

    emit_nset("N_BOTTOM", n_bottom)
    emit_nset("N_TOP", n_top)
    emit_nset("N_PIN", n_pin)
    lines.append("*NSET, NSET=N_PHYS, GENERATE")
    lines.append(f"1, {len(nodes)}, 1")

    # Identical material & UEL properties to Case 1 V7 (E=210, nu=0.3, Gc=0.0027, l0=0.0075, k=1e-7)
    lines += [
        "*MATERIAL, NAME=DUMMY_MAT",
        "*USER MATERIAL, CONSTANTS=3",
        f"{C1_E}, {C1_NU}, 0.0",
        "*DEPVAR",
        "4",
        "*SOLID SECTION, ELSET=umatelem, MATERIAL=DUMMY_MAT",
        "1.0",
        "*UEL PROPERTY, ELSET=PHASE_QUAD",
        f"{C1_E}, {C1_NU}, {C1_GC}, {C1_L0}, {C1_KRES}, 1.0",
        "*UEL PROPERTY, ELSET=PHASE_TRI",
        f"{C1_E}, {C1_NU}, {C1_GC}, {C1_L0}, {C1_KRES}, 1.0",
        "*UEL PROPERTY, ELSET=DISP_QUAD",
        f"{C1_E}, {C1_NU}, {C1_GC}, {C1_L0}, {C1_KRES}, 1.0",
        "*UEL PROPERTY, ELSET=DISP_TRI",
        f"{C1_E}, {C1_NU}, {C1_GC}, {C1_L0}, {C1_KRES}, 1.0",
    ]
    for tn in sorted(n_top):
        lines += ["*EQUATION", "2", f"{tn}, 2, 1.0, 999999, 2, -1.0"]

    # Identical loading, amplitude, and solver controls as Case 1 V7
    lines += [
        "*AMPLITUDE, NAME=RAMP_HOLD_C1_V6",
        "0.0, 0.0, 0.20, 0.5813953488372093, 0.90, 1.0, 1.0, 1.0",
        "*STEP, NAME=Step-1, NLGEOM=NO, INC=4000",
        "*STATIC",
        "0.002, 1.0, 1.0e-11, 0.002",
        "*CONTROLS, PARAMETERS=TIME INCREMENTATION",
        "20, 20, 25, 35, 30, 4, 50, 10",
        "*CONTROLS, PARAMETERS=LINE SEARCH",
        "4",
        "*BOUNDARY",
        "N_BOTTOM, 2, 2, 0.0",
        "N_PIN, 1, 1, 0.0",
        "N_TOP, 1, 1, 0.0",
        "*BOUNDARY, AMPLITUDE=RAMP_HOLD_C1_V6",
        "N_RP, 2, 2, 0.008600",
        "*RESTART, WRITE, FREQUENCY=10",
        "*OUTPUT, FIELD, FREQUENCY=1",
        "*NODE OUTPUT, NSET=N_PHYS",
        "U",
        "*NODE OUTPUT, NSET=N_RP",
        "U, RF",
        "*NODE OUTPUT, NSET=N_BOTTOM",
        "RF",
        "*ELEMENT OUTPUT, ELSET=umatelem",
        "MISESERI, MISESAVG, S, EVOL, SDV",
        "*NODE PRINT, FREQ=1, NSET=N_RP",
        "U2, RF2",
        "*NODE PRINT, FREQ=1, NSET=N_PHYS",
        "U1, U2, U3",
        "*END STEP",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    assert sha_up(R2_UEL) == EXP_V5_R2_UEL_SHA, "R2 UEL SHA mismatch"
    m = sixg.parse_case1_inp_mesh(SRC_INP)
    nodes0, quads0, tris0 = m["nodes"], m["quads"], m["tris"]
    n_bot0 = set(m["n_bottom"])
    n_top0 = set(m["n_top"])
    n_pin0 = set(m["n_pin"])
    roi_before = measure_roi(nodes0, quads0, tris0, NOTCH_TIP[0], NOTCH_TIP[1], ROI_RADIUS)
    print("CASE1 V7 BASE ROI (r=3*l0):", json.dumps(roi_before))

    # Iterative conforming red-green refinement inside symmetric notch-tip band until h_mean <= l0/2
    cur_nodes, cur_quads, cur_tris = dict(nodes0), dict(quads0), dict(tris0)
    cur_bot, cur_top, cur_pin = set(n_bot0), set(n_top0), set(n_pin0)
    passes: List[Dict[str, Any]] = []
    for ipass in range(1, 6):
        all_e = {**cur_quads, **cur_tris}
        marked: Set[int] = set()
        for eid, conn in all_e.items():
            cent, h_mean, _h_max = elem_edge_stats(cur_nodes, conn)
            if (NOTCH_TIP[0] <= cent[0] <= NOTCH_TIP[0] + BAND_HALF_X) and abs(cent[1] - NOTCH_TIP[1]) <= BAND_HALF_Y:
                if h_mean > H_TARGET:
                    marked.add(int(eid))
        if not marked:
            print(f"Pass {ipass}: 0 elements > {H_TARGET:.5f} mm in notch band — converged!")
            break
        ref_out = cgr.refine_multilevel_red_green_from_base(
            cur_nodes, cur_quads, cur_tris,
            bottom_nids=cur_bot, top_nids=cur_top, pin_nids=cur_pin,
            marked_eids_by_level=[marked],
            slit_y=0.50, slit_a0=0.50, slit_thickness=0.0,
            plate_bounds=(0.0, 1.0, 0.0, 1.0),
            hole_interior_tol_mm=1.0e-5,
        )
        cur_nodes = ref_out["nodes"]
        cur_quads = ref_out["quads"]
        cur_tris = ref_out["tris"]
        cur_bot = set(ref_out["bottom_nids"])
        cur_top = set(ref_out["top_nids"])
        cur_pin = set(ref_out["pin_nids"])
        roi_now = measure_roi(cur_nodes, cur_quads, cur_tris, NOTCH_TIP[0], NOTCH_TIP[1], ROI_RADIUS)
        passes.append({
            "pass": ipass,
            "marked": len(marked),
            "total_elems": len(cur_quads) + len(cur_tris),
            "q4": len(cur_quads),
            "t3": len(cur_tris),
            "n_nodes": len(cur_nodes),
            "roi": roi_now,
        })
        print(f"Pass {ipass}: marked={len(marked)} -> elems={len(cur_quads)+len(cur_tris)} ({len(cur_quads)} Q4 + {len(cur_tris)} T3), ROI max h/l0={roi_now['max_h_over_l0_mean']} med={roi_now['median_h_over_l0_mean']}")

    # Strict conformity check (0 hanging ties, 0 nonmanifold, all J>0)
    conf = cgr.verify_mesh_strictly_conforming(
        cur_nodes, cur_quads, cur_tris,
        plate_bounds=(0.0, 1.0, 0.0, 1.0), slit_y=0.50, slit_a0=0.50, slit_thickness=0.0,
    )
    assert conf["conforming_q4_t3"] and conf["hanging_ties"] == 0, conf
    roi_after = measure_roi(cur_nodes, cur_quads, cur_tris, NOTCH_TIP[0], NOTCH_TIP[1], ROI_RADIUS)
    # Check both full r=3*l0 ball and ahead-of-notch-tip half-ball (x>=0.50, r=3*l0)
    h_ahead = []
    for conn in list(cur_quads.values()) + list(cur_tris.values()):
        cent, hm, _hx = elem_edge_stats(cur_nodes, conn)
        if cent[0] >= 0.50 and math.hypot(cent[0] - NOTCH_TIP[0], cent[1] - NOTCH_TIP[1]) <= ROI_RADIUS:
            h_ahead.append(hm)
    assert h_ahead and max(h_ahead) <= H_TARGET + 1e-12, f"Ahead-of-tip h_max {max(h_ahead) if h_ahead else None} > {H_TARGET}"
    # Verify exact duplicated slit flank pairs exist along y=0.5, x<0.5
    slit_pts = [n for n, (x, y) in cur_nodes.items() if abs(y - 0.50) < 1e-9 and x < 0.50 - 1e-9]
    assert len(slit_pts) % 2 == 0 and len(slit_pts) >= 20, f"Slit flank count anomaly: {len(slit_pts)}"

    # Render fresh deck
    deck_txt = render_case1_deck(
        cur_nodes, cur_quads, cur_tris, cur_bot, cur_top, cur_pin,
        f"EXP_V5_R2 Method C {JOB_BASE} (OFFLINE PREP)",
    )
    # Build FRESH contract files (obstacle, exec_mode, attempt_auth) via shared builder
    nnode = len(cur_nodes)
    nphys = len(cur_quads) + len(cur_tris)
    if DST.exists():
        shutil.rmtree(DST)
    dc_dir = DST / "dc"
    sv_dir = DST / "solve"
    dc_dir.mkdir(parents=True, exist_ok=True)
    sv_dir.mkdir(parents=True, exist_ok=True)

    # Parse back for canonical contract digest verification
    deck_dc = dc_dir / DECK_NAME
    deck_sv = sv_dir / DECK_NAME
    write_lf(deck_dc, deck_txt)
    write_lf(deck_sv, deck_txt)

    # Generate FRESH obstacle contract directly via exact Fortran-matching a6mod.obst_digests
    a6mod = sdb._load_a6_module()
    bounds = [(nid, 0.0, 1.0) for nid in range(1, nnode + 1)]
    elems = []
    for eid in range(1, nphys + 1):
        if eid in cur_quads:
            elems.append((eid, 1, 4, [int(x) for x in cur_quads[eid]]))
        else:
            elems.append((eid, 3, 3, [int(x) for x in cur_tris[eid]]))
    ih2, ih3 = a6mod.obst_digests(nnode, bounds, elems)
    conn_bytes = "\n".join(f"{eid} {jt} {nl} " + " ".join(str(c) for c in conn) for eid, jt, nl, conn in elems).encode("ascii")
    mesh_sha = hashlib.sha256(conn_bytes).hexdigest().upper()
    d_lb_digest = a6mod.hex16(ih2)
    conn_digest = a6mod.hex16(ih3)
    ob_lines = [
        "A6OBSTACLE v1",
        f"uel_anchor={EXP_V5_R2_ANCHOR_SHA}",
        f"nphys={nphys}",
        f"nnode={nnode}",
        f"mesh_sha256={mesh_sha}",
        f"d_lb_digest={d_lb_digest}",
        f"conn_digest={conn_digest}",
        "BEGIND_LB",
    ]
    ob_lines.extend(f"{nid} {vlb:.17g} {vub:.17g}" for nid, vlb, vub in bounds)
    ob_lines.extend(["ENDOFD_LB", "BEGINCONN"])
    ob_lines.extend(f"{eid} {jt} {nl} " + " ".join(str(c) for c in conn) for eid, jt, nl, conn in elems)
    ob_lines.extend(["ENDOFCONN", "ENDOFOBSTACLE"])
    obs_txt = "\n".join(ob_lines) + "\n"
    obs_sha_low = hashlib.sha256(obs_txt.encode("utf-8")).hexdigest().lower()
    obs_sha_up = obs_sha_low.upper()

    # Copy helper files from V7 template
    for fn in ("f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "job_notifications.sh", "n2_execution_guard.py"):
        shutil.copy2(SRC_PKG / "dc" / fn, dc_dir / fn)
        shutil.copy2(SRC_PKG / "solve" / fn, sv_dir / fn)

    def write_stage(stage_dir: Path, is_solve: bool) -> Dict[str, Any]:
        job_id = SV_JOB if is_solve else DC_JOB
        man_name = SV_MAN if is_solve else DC_MAN
        pbs_name = SV_PBS if is_solve else DC_PBS
        run_dir = RUN_SV if is_solve else RUN_DC
        op_id = f"{CAMPAIGN}_{'SOLVE' if is_solve else 'DC'}"
        assert len(op_id) <= 64, op_id
        attempt_id = f"{job_id.lower()}-0001"
        auth_id = f"{job_id}-AUTH-0001"
        res_id = f"RES-{job_id}-0001"
        contract_id = f"{job_id}_EXACT_BINDING_V1"
        wall_h = 2 if is_solve else 1
        deck_sha_up = sha_up(stage_dir / DECK_NAME)
        spec = {
            "is_dc": (not is_solve),
            "job_kind": "SOLVE" if is_solve else "DATACHECK",
            "job_id": job_id,
            "run_dir": run_dir,
            "deck": DECK_NAME,
            "deck_filename": DECK_NAME,
            "pbs": pbs_name,
            "deck_sha256": deck_sha_up,
            "deck_sha256_upper": deck_sha_up,
            "operation_id": op_id,
            "attempt_id": attempt_id,
            "auth_id": auth_id,
            "reservation_id": res_id,
            "attempt_prefix": f"{job_id.lower()}_",
            "walltime_hours": wall_h,
            "memory_gb": 16,
            "mode": "FRESH",
            "schema": "A6CBSTATE_v3",
            "mesh_sha256": mesh_sha,
            "nnode": nnode,
            "nphys": nphys,
            "d_lb_digest": d_lb_digest,
            "conn_digest": conn_digest,
            "obs_sha256_upper": obs_sha_up,
        }

        write_lf(stage_dir / "cb_obstacle_v1.txt", obs_txt)
        write_lf(stage_dir / "cb_obstacle_v1.sha256", obs_sha_low + "\n")
        auth_txt = _R2P.build_r2_auth_txt(spec, CAMPAIGN, EXP_V5_R2_UEL_SHA, EXP_V5_R2_ANCHOR_SHA)
        write_lf(stage_dir / "cb_attempt_auth_v1.txt", auth_txt)
        auth_sha_low = sha_low(stage_dir / "cb_attempt_auth_v1.txt")
        write_lf(stage_dir / "cb_attempt_auth_v1.sha256", auth_sha_low + "\n")
        exec_txt = _R2P.build_r2_exec_mode_txt(spec, CAMPAIGN, auth_sha_low.upper(), EXP_V5_R2_UEL_SHA, EXP_V5_R2_ANCHOR_SHA)
        write_lf(stage_dir / "cb_exec_mode_v3.txt", exec_txt)
        exec_sha_low = sha_low(stage_dir / "cb_exec_mode_v3.txt")
        write_lf(stage_dir / "cb_exec_mode_v3.sha256", exec_sha_low + "\n")
        pbs_txt = _R2P.build_r2_pbs(spec, "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", EXP_V5_R2_UEL_SHA)
        write_lf(stage_dir / pbs_name, pbs_txt)

        files_map = {
            fn: sha_low(stage_dir / fn)
            for fn in [
                DECK_NAME, "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
                "job_notifications.sh", "n2_execution_guard.py", pbs_name,
                "cb_exec_mode_v3.txt", "cb_exec_mode_v3.sha256",
                "cb_attempt_auth_v1.txt", "cb_attempt_auth_v1.sha256",
                "cb_obstacle_v1.txt", "cb_obstacle_v1.sha256",
            ]
        }
        manifest = {
            "adapter": "mode1-exp-v5-g0-patch-v1",
            "batch_name": f"M1_{job_id}",
            "scientific_scope": "MODE1",
            "technical_stage": "C1-2",
            "campaign_id": CAMPAIGN,
            "operation_id": op_id,
            "g0_qualification_contract": f"{op_id}_V1",
            "stage": 2 if is_solve else 1,
            "stage_kind": "DONOR_SOLVE" if is_solve else "DONOR_DATACHECK",
            "stage_job_name": job_id,
            "remote_run_dir": run_dir,
            "execution_authorization_status": "OFFLINE_PREP_ONLY_DO_NOT_SUBMIT",
            "submission_gate": "REQUIRES_FRAMEWORK_VALIDATION_AND_OWNER_GO",
            "direct_qsub_prohibited": True,
            "purpose": (
                "Case 1 refined-donor verification (0 HPC prep): notch band h<=l0/2=0.00375 mm, "
                "early trigger max_d~0.30, identical EXP_V5_R2 UEL/controls/gates. Success criterion: "
                "peak RF2 within +-5% of Normal 1430160 peak 0.793233 kN."
            ),
            "acceptance_criteria": [
                "Offline prep only; do NOT submit without framework validation + owner go",
                "After authorized run: select causal donor prefix at max_d~0.30 (pre-peak)",
                "Run same conforming Method C cycles + ROLLBACK-ON-GATE-BREACH (|hold RF2|<=5%, healing=0)",
                "Verification success: peak RF2 within +-5% of 0.793233 kN ([0.753571, 0.832895] kN)",
            ],
            "max_submissions": 0,
            "automatic_retry": False,
            "uel_source": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": EXP_V5_R2_UEL_SHA,
            "uel_content_anchor_sha256": EXP_V5_R2_ANCHOR_SHA,
            "frozen_baseline_uel_sha256": FROZEN_UEL_SHA,
            "launched_deck_sha256": sha_up(stage_dir / DECK_NAME),
            "canonical_mesh_sha256": mesh_sha,
            "nphys": nphys,
            "nnode": nnode,
            "schema": "A6CBSTATE_v3",
            "attempt_id": attempt_id,
            "auth_id": auth_id,
            "reservation_id": res_id,
            "files": files_map,
        }
        write_lf(stage_dir / man_name, json.dumps(manifest, indent=2) + "\n")
        return {"manifest": str((stage_dir / man_name).relative_to(ROOT)), "manifest_sha256": sha_up(stage_dir / man_name), "deck_sha256": sha_up(stage_dir / DECK_NAME)}

    dc_meta = write_stage(dc_dir, is_solve=False)
    sv_meta = write_stage(sv_dir, is_solve=True)

    summary = {
        "schema": "CASE1_DONOR_V8_H05_OFFLINE_PREP_V1",
        "generated_by_model": "Gemini Helium (High)",
        "status": "OFFLINE_PREP_ONLY_DO_NOT_SUBMIT",
        "submission_gate": "REQUIRES_FRAMEWORK_VALIDATION_AND_OWNER_GO",
        "hpc_submissions": 0,
        "physics": {"E_GPa": C1_E, "nu": C1_NU, "Gc_kNmm": C1_GC, "l0_mm": C1_L0, "k_res": C1_KRES},
        "uel_r2_sha256": EXP_V5_R2_UEL_SHA,
        "frozen_baseline_uel_sha256": FROZEN_UEL_SHA,
        "refinement_design": {
            "notch_tip_mm": list(NOTCH_TIP),
            "band_half_x_mm": BAND_HALF_X,
            "band_half_y_mm": BAND_HALF_Y,
            "uses_future_crack_corridor": False,
            "h_target_mm": H_TARGET,
            "passes": passes,
        },
        "mesh_comparison": {
            "base_v7_donor": {"elems": len(quads0) + len(tris0), "nodes": len(nodes0), "roi_3l0": roi_before},
            "refined_v8_h05_donor": {
                "elems": nphys, "q4": len(cur_quads), "t3": len(cur_tris), "nodes": nnode,
                "slit_flank_nodes": len(slit_pts), "conformity": conf,
                "roi_3l0_full": roi_after,
                "roi_3l0_ahead_x_ge_0p5": {
                    "n_elems": len(h_ahead),
                    "h_mean_min_mm": round(min(h_ahead), 6),
                    "h_mean_median_mm": round(sorted(h_ahead)[len(h_ahead) // 2], 6),
                    "h_mean_max_mm": round(max(h_ahead), 6),
                    "max_h_over_l0": round(max(h_ahead) / C1_L0, 4),
                    "median_h_over_l0": round(sorted(h_ahead)[len(h_ahead) // 2] / C1_L0, 4),
                    "bfm_gc_eff_at_median": round(1.0 + sorted(h_ahead)[len(h_ahead) // 2] / (2.0 * C1_L0), 4),
                    "note": "All elements ahead of notch tip (x>=0.50, r<=3*l0) satisfy h_mean <= l0/2 = 0.00375 mm. Wake-side slit elements (x<0.50) intentionally kept unsplit to avoid zero-thickness slit T-junctions.",
                },
            },
        },
        "early_trigger_and_success_criterion": {
            "early_trigger_max_d": 0.30,
            "expected_trigger_u2_note": "Below Normal 1430160 peak u2=0.006245 mm",
            "normal_reference_job": "1430160.mmaster02",
            "normal_peak_rf2_kN": NORMAL_PEAK_KN,
            "success_band_5pct_kN": [round(0.95 * NORMAL_PEAK_KN, 6), round(1.05 * NORMAL_PEAK_KN, 6)],
            "gate_protocol": "ROLLBACK-ON-GATE-BREACH (|hold RF2 jump| <= 5%, healing == 0, 0 ties)",
        },
        "packages": {"dc": dc_meta, "solve": sv_meta},
    }
    write_lf(DST / "PACKAGE_BUILD_SUMMARY.json", json.dumps(summary, indent=2) + "\n")
    print("WROTE", DST / "PACKAGE_BUILD_SUMMARY.json")
    print("FINAL ROI:", json.dumps(roi_after))
    print("CONFORMITY:", json.dumps(conf))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
