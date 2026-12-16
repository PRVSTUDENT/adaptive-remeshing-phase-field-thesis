#!/usr/bin/env python3
"""Native Abaqus EXP_V5_R1 Lane B Adapter, Output Parser, and Restart-Parity Package Builder.

Bridges adaptive_increment_controller.py to native Abaqus 2023 + EXP_V5_R1 (40D3803C...)
while preserving fail-closed safety: zero unapproved qsub invocations, zero modifications to
scripts/hpc/, frozen UEL CE8D5EDC, or EXP_V5_R1 Fortran source.
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import struct
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
V2_DIR = REPO_ROOT / "results" / "validation" / "cross_benchmark_resolution_v2"
V1_DIR = REPO_ROOT / "results" / "validation" / "cross_benchmark_regression_v1"
A6_MAT = (
    REPO_ROOT
    / "models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_IRR_EXP_OBSTACLE_V1/run_irr_exp_obstacle_v1_matrix.py"
)

for _p in (str(THIS_DIR), str(V2_DIR), str(V1_DIR), str(REPO_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import adaptive_increment_controller as aic  # noqa: E402
import audit_g0_r1_1429277_seven_groups as g0_audit  # noqa: E402
import offline_solver_harness as osh  # noqa: E402
import shared_deck_and_pkg_builder_v2 as bld  # noqa: E402

EXP_V5_R1_REL = "models/pandey_kumar_mode1/334_crossbench_committed_obstacle_v1/f42_mixed_uel_committed_obstacle_exp_v5_r1.for"
EXP_V5_R1_SHA256 = "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120"
EXP_V5_R1_ANCHOR = "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F"
FROZEN_PROD_SHA256 = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
OUT_PKG_ROOT = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"


def sha256_upper(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def sha256_lower(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().lower()


def verify_pinned_exp_v5_r1() -> Path:
    p = REPO_ROOT / EXP_V5_R1_REL
    if not p.is_file():
        raise FileNotFoundError(f"Missing EXP_V5_R1 source: {p}")
    actual = sha256_upper(p)
    if actual != EXP_V5_R1_SHA256:
        raise RuntimeError(f"EXP_V5_R1 SHA256 mismatch: {actual} != {EXP_V5_R1_SHA256}")
    txt = p.read_text(encoding="latin-1")
    if EXP_V5_R1_ANCHOR[:32] not in txt or EXP_V5_R1_ANCHOR[32:] not in txt:
        raise RuntimeError(f"EXP_V5_R1 anchor halves missing in {p.name}")
    return p


def _load_a6():
    spec = importlib.util.spec_from_file_location("a6_mat_native", str(A6_MAT))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def write_exp_v5_r1_contract_files(
    pkg_dir: Path,
    *,
    job_name: str,
    inp_sha256_upper: str,
    nodes: Dict[int, Tuple[float, float]],
    quads: Dict[int, List[int]],
    tris: Dict[int, List[int]],
    lb_by_nid: Dict[int, float],
    ub_by_nid: Optional[Dict[int, float]] = None,
    mode: str = "FRESH",
    predecessor_job: str = "NONE",
    predecessor_run_dir: str = "NONE",
    predecessor_reservation: str = "NONE",
    hold_step: int = 0,
    hold_inc: int = 0,
    snapshot_sha256: str = "NONE",
    predecessor_receipt_sha256: str = "NONE",
    campaign_id: str,
    operation_id: str,
    attempt_id: str,
    auth_id: str,
) -> Dict[str, Any]:
    """Emit EXP_V5_R1 (40D3803C) positional A6EXECMODE v3 + A6ATTEMPTAUTH v1 + A6OBSTACLE v1."""
    if mode not in ("FRESH", "RESTART"):
        raise ValueError(f"Invalid mode {mode!r}; must be FRESH or RESTART")
    nn, nphys = bld._validate_mesh_contiguous(nodes, quads, tris)
    mod = _load_a6()

    bounds: List[Tuple[int, float, float]] = []
    for nid in range(1, nn + 1):
        vlb = float(lb_by_nid.get(nid, 0.0))
        vub = float(ub_by_nid.get(nid, 1.0)) if ub_by_nid is not None else 1.0
        if not (0.0 <= vlb <= vub <= 1.0):
            raise ValueError(f"Invalid bound at nid={nid}: [{vlb}, {vub}]")
        bounds.append((nid, vlb, vub))

    elems: List[Tuple[int, int, int, List[int]]] = []
    for eid in range(1, nphys + 1):
        if eid in quads:
            elems.append((eid, 1, 4, [int(x) for x in quads[eid]]))
        else:
            elems.append((eid, 3, 3, [int(x) for x in tris[eid]]))

    pkg_dir.mkdir(parents=True, exist_ok=True)
    ih2, ih3 = mod.obst_digests(nn, bounds, elems)
    conn_bytes = "\n".join(
        f"{eid} {jt} {nl} " + " ".join(str(c) for c in conn) for eid, jt, nl, conn in elems
    ).encode("ascii")
    mesh_sha = hashlib.sha256(conn_bytes).hexdigest().upper()
    conn_digest = mod.hex16(ih3)
    lb_digest = mod.hex16(ih2)

    # A6OBSTACLE v1 MUST bind EXP_V5_R1 anchor (4668DEFBD152...)
    ob_lines = [
        "A6OBSTACLE v1",
        f"uel_anchor={EXP_V5_R1_ANCHOR}",
        f"nphys={nphys}",
        f"nnode={nn}",
        f"mesh_sha256={mesh_sha}",
        f"d_lb_digest={lb_digest}",
        f"conn_digest={conn_digest}",
        "BEGIND_LB",
    ]
    ob_lines.extend(f"{nid} {vlb:.17g} {vub:.17g}" for nid, vlb, vub in bounds)
    ob_lines.append("ENDOFD_LB")
    ob_lines.append("BEGINCONN")
    ob_lines.extend(
        f"{eid} {jt} {nl} " + " ".join(str(c) for c in conn) for eid, jt, nl, conn in elems
    )
    ob_lines.extend(["ENDOFCONN", "ENDOFOBSTACLE"])
    ob_p = pkg_dir / "cb_obstacle_v1.txt"
    ob_p.write_bytes(("\n".join(ob_lines) + "\n").encode("ascii"))
    ob_sha = sha256_lower(ob_p)
    ob_sha_p = pkg_dir / "cb_obstacle_v1.sha256"
    ob_sha_p.write_bytes((ob_sha.upper() + "\n").encode("ascii"))

    # Emit A6ATTEMPTAUTH v1 FIRST (exact IAUTH_SCAN 19-line positional layout) so auth_sha256 can bind it
    au_lines = [
        "A6ATTEMPTAUTH v1",
        f"auth_id={auth_id}",
        f"attempt={attempt_id}",
        f"campaign={campaign_id}",
        f"operation={operation_id}",
        f"job={job_name}",
        f"pred={predecessor_job}",
        f"pred_reservation={predecessor_reservation}",
        f"uel_sha256={EXP_V5_R1_SHA256}",
        f"uel_anchor_sha256={EXP_V5_R1_ANCHOR}",
        f"deck_sha256={inp_sha256_upper}",
        f"mesh_sha256={mesh_sha}",
        f"hold_step={int(hold_step)}",
        f"hold_inc={int(hold_inc)}",
        f"snapshot_sha256={snapshot_sha256}",
        f"receipt_sha256={predecessor_receipt_sha256}",
        "schema=A6CBSTATE_v3",
        f"mode={mode}",
        "ENDOFAUTH",
    ]
    au_p = pkg_dir / "cb_attempt_auth_v1.txt"
    au_p.write_bytes(("\n".join(au_lines) + "\n").encode("ascii"))
    au_sha = sha256_lower(au_p)
    au_sha_p = pkg_dir / "cb_attempt_auth_v1.sha256"
    au_sha_p.write_bytes((au_sha.upper() + "\n").encode("ascii"))

    # Emit A6EXECMODE v3 (exact IAUTH_MODE 22-line positional layout)
    ex_lines = [
        "A6EXECMODE v3",
        f"mode={mode}",
        f"job={job_name}",
        f"pred={predecessor_job}",
        f"nphys={nphys}",
        f"pred_dir={predecessor_run_dir}",
        f"campaign={campaign_id}",
        f"operation={operation_id}",
        f"uel_sha256={EXP_V5_R1_SHA256}",
        f"uel_anchor_sha256={EXP_V5_R1_ANCHOR}",
        f"deck_sha256={inp_sha256_upper}",
        f"mesh_sha256={mesh_sha}",
        f"pred_reservation={predecessor_reservation}",
        f"hold_step={int(hold_step)}",
        f"hold_inc={int(hold_inc)}",
        f"snapshot_sha256={snapshot_sha256}",
        f"receipt_sha256={predecessor_receipt_sha256}",
        "schema=A6CBSTATE_v3",
        "marker_bytes=4",
        f"attempt={attempt_id}",
        f"auth_sha256={au_sha.upper()}",
        "auth_digest_file=cb_attempt_auth_v1.sha256",
    ]
    ex_p = pkg_dir / "cb_exec_mode_v3.txt"
    ex_p.write_bytes(("\n".join(ex_lines) + "\n").encode("ascii"))
    ex_sha = sha256_lower(ex_p)
    ex_sha_p = pkg_dir / "cb_exec_mode_v3.sha256"
    ex_sha_p.write_bytes((ex_sha.upper() + "\n").encode("ascii"))

    return {
        "mode": mode,
        "nnode": nn,
        "nphys": nphys,
        "mesh_sha256": mesh_sha,
        "d_lb_digest": lb_digest,
        "conn_digest": conn_digest,
        "d_lb_max": max((b[1] for b in bounds), default=0.0),
        "d_lb_min": min((b[1] for b in bounds), default=0.0),
        "contract_files": {
            "cb_exec_mode_v3.txt": ex_sha,
            "cb_exec_mode_v3.sha256": sha256_lower(ex_sha_p),
            "cb_attempt_auth_v1.txt": au_sha,
            "cb_attempt_auth_v1.sha256": sha256_lower(au_sha_p),
            "cb_obstacle_v1.txt": ob_sha,
            "cb_obstacle_v1.sha256": sha256_lower(ob_sha_p),
        },
    }


def write_exp_v5_r1_deck(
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
    step_mode: str = "HOLD_AND_RIKS",
    u2_step1: float = 0.0050,
    u2_step2: float = 0.0100,
    job_label: str = "EXP5R1_MODEL",
    freq_dat_phys: int = 5,
    include_restart_read: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Generate clean EXP_V5_R1 (40D3803C) Abaqus input deck with U3 output, zero UR3, zero N_RP,1,1."""
    if include_restart_read is not None:
        # Abaqus *RESTART, READ deck for same-mesh continuation under A6EXECMODE=2
        step_prev = int(include_restart_read.get("step", 1))
        inc_prev = int(include_restart_read.get("inc", 1))
        u2_target = float(include_restart_read["u2_target_mm"])
        step_name = str(include_restart_read.get("step_name", "Step-2-Restart-Advance"))
        lines = [
            "*HEADING",
            f"EXP_V5_R1 Restart Continuation {job_label} from STEP={step_prev}, INC={inc_prev}",
            f"*RESTART, READ, STEP={step_prev}, INC={inc_prev}, END STEP",
            f"*STEP, NAME={step_name}, NLGEOM=NO, INC=1000",
            "*STATIC",
            "0.05, 1.0, 1.0e-7, 0.1",
            "*BOUNDARY, OP=MOD",
            f"N_RP, 2, 2, {u2_target:.8f}",
            "*RESTART, WRITE, FREQUENCY=1",
            "*OUTPUT, FIELD, FREQUENCY=1",
            "*NODE OUTPUT, NSET=N_PHYS\nU",
            "*NODE OUTPUT, NSET=N_RP\nU, RF",
            "*NODE OUTPUT, NSET=N_BOTTOM\nRF",
            "*ELEMENT OUTPUT, ELSET=umatelem\nS, MISESERI, MISESAVG, EVOL, SDV",
            "*NODE PRINT, FREQ=1, NSET=N_RP\nU2, RF2",
            "*NODE PRINT, FREQ=1, NSET=N_PHYS\nU1, U2, U3",
            "*END STEP",
            "",
        ]
        out_inp.parent.mkdir(parents=True, exist_ok=True)
        out_inp.write_bytes("\n".join(lines).encode("utf-8"))
        nn, num_phys = bld._validate_mesh_contiguous(nodes, quads, tris)
        return {
            "n_nodes": nn, "n_quads": len(quads), "n_tris": len(tris), "n_phys": num_phys,
            "n_bottom": len(bottom_nids), "n_top": len(top_nids), "pin_node": pin_nid,
            "rp_node": max(999999, nn + 1), "n_hanging_equations": len(hanging_ties or []),
            "inp_sha256": sha256_lower(out_inp), "restart_read": True,
        }

    # Build base FRESH 3-layer deck then sanitize to EXP_V5_R1 contract
    dstats = bld.write_3layer_exp_v5_deck(
        out_inp,
        nodes,
        quads,
        tris,
        bottom_nids=bottom_nids,
        top_nids=top_nids,
        pin_nid=pin_nid,
        rp_coords=rp_coords,
        l0_mm=l0_mm,
        gc_kn_mm=gc_kn_mm,
        e_gpa=e_gpa,
        nu=nu,
        k_res=k_res,
        fix_top_u1=fix_top_u1,
        hanging_ties=hanging_ties,
        d_by_nid=d_by_nid,
        gp_h_by_elem=gp_h_by_elem,
        step_mode=step_mode,
        u2_step1=u2_step1,
        u2_step2=u2_step2,
        job_label=job_label,
        include_nodal_phase_output=True,
        output_freq_step2=1,
    )
    txt = out_inp.read_text(encoding="utf-8")
    txt = txt.replace(f"** Abaqus Input Deck - EXP_V5 ({bld.EXP_V5_SHA256[:8]})", f"** Abaqus Input Deck - EXP_V5_R1 ({EXP_V5_R1_SHA256[:8]})")
    txt = txt.replace("EXP_V5 Method C ", "EXP_V5_R1 Method C ")
    txt = txt.replace("N_RP, 1, 1, 0.0\n", "")
    txt = txt.replace("*NODE OUTPUT, NSET=N_PHYS\nU, UR", "*NODE OUTPUT, NSET=N_PHYS\nU")
    txt = txt.replace("*NODE OUTPUT\nU", "*NODE OUTPUT, NSET=N_PHYS\nU")
    txt = txt.replace("*NODE PRINT, FREQ=1, NSET=N_PHYS\nU1, U2, UR3", f"*NODE PRINT, FREQ={freq_dat_phys}, NSET=N_PHYS\nU1, U2, U3")
    if "*NODE PRINT, FREQ=" not in txt or "U1, U2, U3" not in txt:
        txt = txt.replace(
            "*NODE PRINT, FREQ=1, NSET=N_RP\nU2, RF2",
            f"*NODE PRINT, FREQ=1, NSET=N_RP\nU2, RF2\n*NODE PRINT, FREQ={freq_dat_phys}, NSET=N_PHYS\nU1, U2, U3",
        )
    txt = txt.replace("*OUTPUT, FIELD, FREQUENCY=5", "*OUTPUT, FIELD, FREQUENCY=1")
    txt = txt.replace("*OUTPUT, FIELD, FREQUENCY=2", "*OUTPUT, FIELD, FREQUENCY=1")
    assert "UR3" not in txt and "U, UR" not in txt and "N_RP, 1, 1" not in txt
    assert "U1, U2, U3" in txt and "NSET=N_PHYS" in txt
    out_inp.write_bytes(txt.encode("utf-8"))
    dstats["inp_sha256"] = sha256_lower(out_inp)
    dstats["restart_read"] = False
    return dstats


def _parse_sta_rows(sta_path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for ln in sta_path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+", ln)
        if m:
            rows.append({
                "step": int(m.group(1)),
                "inc": int(m.group(2)),
                "attempts": int(m.group(3)),
                "severe": int(m.group(4)),
                "equil": int(m.group(5)),
                "total_iter": int(m.group(6)),
            })
    return rows


def _parse_energy_csv(csv_path: Path) -> List[Dict[str, float]]:
    out: List[Dict[str, float]] = []
    with csv_path.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            cleaned = {k.strip(): float(v.strip()) for k, v in row.items() if k and v is not None}
            if cleaned:
                out.append(cleaned)
    return out


def parse_native_evidence_dir_to_trial(
    evidence_dir: Path,
    mesh: aic.MeshModel,
    *,
    prev_state: Optional[aic.CommittedState] = None,
) -> aic.TrialStepResult:
    """Parse real cluster EXP_V5_R1 evidence directory (.sta, .msg, .dat, odb_extract.json, uel_energy_balance.csv, .bin) into TrialStepResult."""
    bin_path = evidence_dir / "cb_committed_state_v3.bin"
    rcpt_path = evidence_dir / "cb_hold_receipt_v3.manifest"
    csv_path = evidence_dir / "uel_energy_balance.csv"
    odb_path = evidence_dir / "odb_extract.json"
    dat_files = sorted(evidence_dir.glob("*.dat"))
    sta_files = sorted(evidence_dir.glob("*.sta"))
    if not (bin_path.is_file() and rcpt_path.is_file() and csv_path.is_file() and odb_path.is_file() and dat_files and sta_files):
        raise FileNotFoundError(f"Incomplete native evidence directory: {evidence_dir}")

    snap = g0_audit.parse_fortran_snapshot_bin(bin_path)
    rcpt = g0_audit.parse_receipt_manifest(rcpt_path)
    ueb_rows = _parse_energy_csv(csv_path)
    odb = json.loads(odb_path.read_text(encoding="utf-8"))
    sta_rows = _parse_sta_rows(sta_files[0])
    dat_incs = g0_audit.parse_dat_increments(dat_files[0])

    all_frames = [
        fr
        for stp in odb.get("steps", [])
        for fr in stp.get("frames", [])
        if int(fr.get("increment", 0)) > 0
    ]
    if not sta_rows or not all_frames:
        return aic.TrialStepResult(
            converged=False, u_ext_mm=prev_state.u_ext_mm if prev_state else 0.0,
            u_disp={}, d_node={}, d_elem={}, gp_h={},
            rf2_kN=0.0, rf2_top_kN=0.0, rf2_bot_kN=0.0, e_elastic_kNmm=0.0, e_fracture_kNmm=0.0,
            mech_free_res_kN=float("inf"), phase_kkt_res_kNmm=float("inf"),
            internal_increments=0, internal_iters=0, internal_cutbacks=0,
            failure_reason="EMPTY_STA_OR_ODB_FRAMES",
        )

    last_fr = all_frames[-1]
    rp_key = next(iter(last_fr["rp_u"]))
    u2_end = float(last_fr["rp_u"][rp_key][1])
    rf2_top = float(last_fr["rp_rf"][rp_key][1])
    rf2_bot = float(sum(float(v[1]) for v in last_fr["bot_rf"].values()))
    last_ueb = ueb_rows[-1]
    e_el = float(last_ueb["E_elastic_kNmm"])
    e_fr = float(last_ueb["E_fracture_kNmm"])

    nn = len(mesh.nodes)
    u_fr = last_fr["phys_u"]
    u_disp = {n: (float(u_fr[str(n)][0]), float(u_fr[str(n)][1])) for n in range(1, nn + 1)}

    # Use terminal .dat table U3 (authoritative nodal phase DOF 3) or 64-bit snapshot DN_C if matched
    latest_key = max(dat_incs) if dat_incs else None
    if latest_key is not None and len(dat_incs[latest_key].get("phys", {})) == nn:
        d_node = {n: float(dat_incs[latest_key]["phys"][n][2]) for n in range(1, nn + 1)}
    else:
        d_node = {n: float(snap["dn_c"][n]) for n in range(1, nn + 1)}

    d_elem: Dict[int, float] = {}
    for eid, conn in mesh.quads.items():
        d_elem[eid] = sum(d_node[n] for n in conn) / 4.0
    for eid, conn in mesh.tris.items():
        d_elem[eid] = sum(d_node[n] for n in conn) / 3.0

    # Committed GP history from ODB SDV2 (UMAT layer uses +2*nphys offset; map sorted UMAT EIDs 1:1 to physical 1..nphys)
    sdv2_rows = last_fr["sdvs"]["SDV2"]
    by_umat: Dict[int, Dict[int, float]] = {}
    for ueid, gpt, val in sdv2_rows:
        by_umat.setdefault(int(ueid), {})[int(gpt)] = float(val)
    sorted_ueids = sorted(by_umat)
    all_phys = sorted(list(mesh.quads) + list(mesh.tris))
    gp_h: Dict[Tuple[int, int], float] = {}
    if len(sorted_ueids) == len(all_phys):
        for eid, ueid in zip(all_phys, sorted_ueids):
            n_gp = 4 if eid in mesh.quads else 1
            for g in range(1, n_gp + 1):
                gp_h[(eid, g)] = float(by_umat[ueid][g])
    else:
        for eid in all_phys:
            n_gp = 4 if eid in mesh.quads else 1
            for g in range(1, n_gp + 1):
                gp_h[(eid, g)] = float(snap["sv_h_committed"][eid][g - 1])

    # Evaluate true coupled residuals at final parsed state using _VectorizedMeshPhysics
    tmp_state = aic.CommittedState(
        ext_step=1, remesh_cycle=0, u_ext_mm=u2_end, u_disp=u_disp, d_node=d_node,
        d_elem=d_elem, gp_h=gp_h,
        d_lb=dict(prev_state.d_lb) if prev_state else {n: float(snap["d_lb_n"][n]) for n in range(1, nn + 1)},
        d_ub={n: 1.0 for n in range(1, nn + 1)},
        rf2_kN=rf2_top, rf2_top_kN=rf2_top, rf2_bot_kN=rf2_bot,
        e_elastic_kNmm=e_el, e_fracture_kNmm=e_fr, mesh=mesh.clone(),
    )
    be_check = osh.RealStaggeredCase1Backend()
    eq = osh.verify_state_coupled_equilibrium(tmp_state, be_check, trial_obstacle_lb=tmp_state.d_lb)

    total_iters = sum(int(r["total_iter"]) for r in sta_rows)
    max_it_inc = max(int(r["total_iter"]) for r in sta_rows)
    total_cuts = sum(int(r["attempts"]) - 1 for r in sta_rows)
    subrecs = [
        {
            "cutback_pass": 0,
            "n_sub": len(all_frames),
            "substep_index": i + 1,
            "u_mm": float(fr["rp_u"][next(iter(fr["rp_u"]))][1]),
            "iters": int(sta_rows[i]["total_iter"]) if i < len(sta_rows) else 1,
            "accepted": True,
            "pass_completed": True,
            "in_final_accepted_pass": True,
            "rf2_kN": float(fr["rp_rf"][next(iter(fr["rp_rf"]))][1]),
        }
        for i, fr in enumerate(all_frames)
    ]
    return aic.TrialStepResult(
        converged=True,
        u_ext_mm=u2_end,
        u_disp=u_disp,
        d_node=d_node,
        d_elem=d_elem,
        gp_h=gp_h,
        rf2_kN=rf2_top,
        rf2_top_kN=rf2_top,
        rf2_bot_kN=rf2_bot,
        e_elastic_kNmm=e_el,
        e_fracture_kNmm=e_fr,
        mech_free_res_kN=float(eq["mech_free_res_kN"]),
        phase_kkt_res_kNmm=float(eq["phase_kkt_res_kNmm"]),
        internal_increments=len(sta_rows),
        internal_iters=total_iters,
        max_internal_iters_per_inc=max_it_inc,
        internal_cutbacks=total_cuts,
        substep_records=subrecs,
        attempted_substep_count=len(sta_rows),
        failure_diagnostics={
            "native_receipt_digest": rcpt.get("digest"),
            "native_snap_step": snap.get("step"),
            "imix8_digest_verified": bool(snap.get("imix8_digest_verified")),
        },
    )


class NativeAbaqusBackend:
    """Fail-closed native Abaqus 2023 EXP_V5_R1 SolverBackend adapter.

    Supports:
    - Building self-contained Step-k / FIX-13 remesh execution packages (build_native_step_package)
    - Parsing native Abaqus cluster evidence back into TrialStepResult (parse_native_evidence_dir_to_trial)
    - Failing closed on solve_load_advance / solve_fixed_load_reequilibration unless an approved
      pre-staged local evidence directory or live controller gate authorization is explicitly provided.
    """

    def __init__(self, work_root: Path, *, approved_profile_id: Optional[str] = None) -> None:
        self.work_root = work_root
        self.approved_profile_id = approved_profile_id
        self.uel_path = verify_pinned_exp_v5_r1()

    def build_native_step_package(
        self,
        state: aic.CommittedState,
        *,
        job_name: str,
        remote_run_dir: str,
        operation_id: str,
        u2_target_mm: float,
        mode: str = "FRESH",
        restart_read: Optional[Dict[str, Any]] = None,
        l0_mm: float = 0.0075,
        walltime_hours: int = 2,
        package_dirname: Optional[str] = None,
    ) -> Dict[str, Any]:
        pkg_dir = self.work_root / (package_dirname or job_name)
        pkg_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / bld.NOTIF_SH_REL, pkg_dir / "job_notifications.sh")
        shutil.copy2(REPO_ROOT / bld.GUARD_PY_REL, pkg_dir / "n2_execution_guard.py")
        shutil.copy2(self.uel_path, pkg_dir / self.uel_path.name)

        dc_dir = pkg_dir / "dc"
        sv_dir = pkg_dir / "solve"
        out: Dict[str, Any] = {"job_name": job_name, "mode": mode, "stages": {}}
        for role, sdir, is_dc in (("dc", dc_dir, True), ("solve", sv_dir, False)):
            sdir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO_ROOT / bld.NOTIF_SH_REL, sdir / "job_notifications.sh")
            shutil.copy2(REPO_ROOT / bld.GUARD_PY_REL, sdir / "n2_execution_guard.py")
            shutil.copy2(self.uel_path, sdir / self.uel_path.name)

            inp_path = sdir / f"{job_name}.inp"
            dstats = write_exp_v5_r1_deck(
                inp_path,
                state.mesh.nodes,
                state.mesh.quads,
                state.mesh.tris,
                bottom_nids=sorted(state.mesh.n_bottom),
                top_nids=sorted(state.mesh.n_top),
                pin_nid=sorted(state.mesh.n_pin)[0],
                rp_coords=(0.5, 1.0),
                l0_mm=l0_mm,
                hanging_ties=[(int(t[0]), int(t[1]), int(t[2]), tuple(t[3]) if len(t) == 4 else (1, 2, 3)) for t in state.mesh.hanging_ties],
                d_by_nid=state.d_node if mode == "FRESH" else None,
                gp_h_by_elem=state.gp_h if mode == "FRESH" else None,
                step_mode="HOLD_AND_RIKS",
                u2_step1=state.u_ext_mm,
                u2_step2=u2_target_mm,
                job_label=job_name,
                freq_dat_phys=1,
                include_restart_read=restart_read if mode == "RESTART" else None,
            )
            rdir_stage = f"{remote_run_dir}_{role}"
            jid = f"{job_name}_DC" if is_dc else job_name
            pred_job = str(restart_read.get("pred_job", "NONE")) if restart_read else "NONE"
            pred_dir = str(restart_read.get("pred_dir", "NONE")) if restart_read else "NONE"
            pred_rsv = str(restart_read.get("pred_reservation", "NONE")) if restart_read else "NONE"
            hold_step = int(restart_read.get("step", 0)) if restart_read else 0
            hold_inc = int(restart_read.get("inc", 0)) if restart_read else 0
            snap_sha = str(restart_read.get("pred_snapshot_sha256", "NONE")) if restart_read else "NONE"
            rcpt_sha = str(restart_read.get("pred_receipt_sha256", "NONE")) if restart_read else "NONE"
            csum = write_exp_v5_r1_contract_files(
                sdir,
                job_name=jid,
                inp_sha256_upper=dstats["inp_sha256"].upper(),
                nodes=state.mesh.nodes,
                quads=state.mesh.quads,
                tris=state.mesh.tris,
                lb_by_nid=state.d_lb,
                ub_by_nid=state.d_ub,
                mode=mode,
                predecessor_job=pred_job,
                predecessor_run_dir=pred_dir,
                predecessor_reservation=pred_rsv,
                hold_step=hold_step,
                hold_inc=hold_inc,
                snapshot_sha256=snap_sha,
                predecessor_receipt_sha256=rcpt_sha,
                campaign_id="METHOD_C_LANE_B_NATIVE_V1",
                operation_id=f"{operation_id}_{role.upper()}",
                attempt_id=f"{jid.lower()}-0001",
                auth_id=f"{jid}-AUTH-0001",
            )
            pbs_name = f"submit_{jid}.pbs"
            pbs_p = sdir / pbs_name
            pbs_sha = bld.write_exp_v5_pbs(
                pbs_p, job_name, rdir_stage, inp_path.name, self.uel_path.name,
                walltime_hours=(1 if is_dc else walltime_hours),
                reservation_id=f"RES-{jid}-0001",
                datacheck=is_dc,
                solve_job_for_dc=(job_name if is_dc else None),
                emit_verify_datacheck=is_dc,
                expected_inp_sha256=dstats["inp_sha256"].upper(),
                expected_uel_sha256=EXP_V5_R1_SHA256,
            )
            if mode == "RESTART":
                # Stage predecessor Abaqus restart files (.res,.mdl,.stt,.prt,.odb) and pass oldjob=<pred_job>
                ptxt = pbs_p.read_text(encoding="utf-8")
                stage_pred = (
                    f'PRED_DIR="{pred_dir}"\n'
                    f'PRED_JOB="{pred_job}"\n'
                    f'for EXT in res mdl stt prt odb abq pac sel; do\n'
                    f'    if [[ -f "${{PRED_DIR}}/${{PRED_JOB}}.${{EXT}}" ]]; then cp -p "${{PRED_DIR}}/${{PRED_JOB}}.${{EXT}}" "${{ATTEMPT_DIR}}/${{PRED_JOB}}.${{EXT}}"; fi\n'
                    f'done\n'
                    f'cp -p "${{PRED_DIR}}/cb_hold_receipt_v3.manifest" "${{ATTEMPT_DIR}}/cb_hold_receipt_v3.manifest"\n'
                    f'cp -p "${{PRED_DIR}}/cb_committed_state_v3.bin" "${{ATTEMPT_DIR}}/cb_committed_state_v3.bin"\n'
                )
                ptxt = ptxt.replace('cd "${ATTEMPT_DIR}"\n', stage_pred + 'cd "${ATTEMPT_DIR}"\n')
                ptxt = ptxt.replace(
                    f'input="{inp_path.name}" ',
                    f'input="{inp_path.name}" oldjob="{pred_job}" ',
                )
                pbs_p.write_text(ptxt, encoding="utf-8")
                pbs_sha = sha256_lower(pbs_p)
            files = {
                inp_path.name: dstats["inp_sha256"],
                self.uel_path.name: sha256_lower(sdir / self.uel_path.name),
                "job_notifications.sh": sha256_lower(sdir / "job_notifications.sh"),
                "n2_execution_guard.py": sha256_lower(sdir / "n2_execution_guard.py"),
                pbs_name: pbs_sha,
            }
            files.update(csum["contract_files"])
            cmd = (
                f'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 '
                f'-RemoteCommand "qsub -q entry_imfdfkmq {rdir_stage}/{pbs_name}"'
            )
            man = {
                "adapter": "mode1-exp-v5-g0-patch-v1",
                "batch_name": f"M1_{jid}",
                "scientific_scope": "MODE1",
                "technical_stage": "C1-2",
                "remote_run_dir": rdir_stage,
                "max_submissions": 1,
                "automatic_retry": False,
                "uel_source": EXP_V5_R1_REL,
                "uel_sha256": EXP_V5_R1_SHA256,
                "launched_deck_sha256": dstats["inp_sha256"].upper(),
                "files": files,
                "jobs": [{
                    "id": jid, "job_kind": ("DATACHECK" if is_dc else "SOLVE"),
                    "execution_mode": ("DATACHECK" if is_dc else "SOLVE"),
                    "datacheck": f"{job_name}_DC.dat", "input": inp_path.name,
                    "user_subroutine": self.uel_path.name, "pbs": pbs_name, "command": cmd,
                    "cpus": 1, "memory_gb": 16, "walltime_hours": (1 if is_dc else walltime_hours),
                    "queue": "entry_imfdfkmq", "execution": "single-rank serial", "max_submissions": 1,
                }],
            }
            man_name = f"M1_{jid}_MANIFEST.json"
            (sdir / man_name).write_text(json.dumps(man, indent=2) + "\n", encoding="utf-8")
            out["stages"][role] = {"manifest": str(sdir / man_name), "manifest_sha256": sha256_upper(sdir / man_name), "inp_sha256": dstats["inp_sha256"].upper(), "pbs_sha256": pbs_sha.upper()}
        return out

    def solve_load_advance(self, committed_copy: aic.CommittedState, u_next_mm: float) -> aic.TrialStepResult:
        raise RuntimeError(
            "NATIVE_ABAQUS_SUBMISSION_BLOCKED: live Abaqus job execution cannot run inside offline controller; "
            "stage package with build_native_step_package and release via approved Invoke-Mode1Execution.ps1 manifest."
        )

    def solve_fixed_load_reequilibration(self, transferred_copy: aic.CommittedState) -> aic.TrialStepResult:
        raise RuntimeError(
            "NATIVE_ABAQUS_SUBMISSION_BLOCKED: live fixed-load Abaqus re-equilibration requires independent release via Invoke-Mode1Execution.ps1."
        )


def build_g0_r1_restart_parity_package() -> Dict[str, Any]:
    """Build minimum native EXP_V5_R1 A6EXECMODE=2 RESTART qualification package (18-node G0 patch; independent of 1429337)."""
    verify_pinned_exp_v5_r1()
    ev_g0 = V2_DIR / "native_g0_r1_1429277_solve_evidence"
    pred_rcpt = ev_g0 / "cb_hold_receipt_v3.manifest"
    pred_bin = ev_g0 / "cb_committed_state_v3.bin"
    assert pred_rcpt.is_file() and pred_bin.is_file()

    g0_dc_inp = OUT_PKG_ROOT / "G0_exp5_r1_hanging_patch_q1/dc/PK_EXP5R1_PATCH_EQ_Q1.inp"
    # Parse canonical 18-node, 10-quad G0 geometry directly from archived G0_R1_1429277 audit & deck
    g0_ob = (OUT_PKG_ROOT / "G0_exp5_r1_hanging_patch_q1/dc/cb_obstacle_v1.txt").read_text(encoding="ascii").splitlines()
    i_lb0, i_lb1 = g0_ob.index("BEGIND_LB"), g0_ob.index("ENDOFD_LB")
    lb_by_nid = {int(ln.split()[0]): float(ln.split()[1]) for ln in g0_ob[i_lb0 + 1 : i_lb1]}
    raw_lines = g0_dc_inp.read_text(encoding="utf-8").splitlines()
    nodes: Dict[int, Tuple[float, float]] = {}
    i_n = raw_lines.index("*NODE, NSET=ALLNODES") + 1
    while not raw_lines[i_n].startswith("*"):
        pts = raw_lines[i_n].split(",")
        nid = int(pts[0])
        if nid <= 18:
            nodes[nid] = (float(pts[1]), float(pts[2]))
        i_n += 1
    quads: Dict[int, List[int]] = {}
    i_e = raw_lines.index("*ELEMENT, TYPE=U1, ELSET=PHASE_QUAD") + 1
    while not raw_lines[i_e].startswith("*"):
        pts = [int(x) for x in raw_lines[i_e].split(",")]
        quads[pts[0]] = pts[1:]
        i_e += 1
    snap = g0_audit.parse_fortran_snapshot_bin(pred_bin)
    st_g0 = aic.CommittedState(
        ext_step=1, remesh_cycle=0, u_ext_mm=0.0020,
        u_disp={n: (0.0, 0.0) for n in nodes},
        d_node={n: float(snap["dn_c"][n]) for n in nodes},
        d_elem={eid: sum(float(snap["dn_c"][n]) for n in conn) / 4.0 for eid, conn in quads.items()},
        gp_h={(eid, g): float(snap["sv_h_committed"][eid][g - 1]) for eid in quads for g in range(1, 5)},
        d_lb=lb_by_nid, d_ub={n: 1.0 for n in nodes},
        rf2_kN=0.23779602, rf2_top_kN=0.23779602, rf2_bot_kN=-0.23779602,
        e_elastic_kNmm=0.0, e_fracture_kNmm=0.0,
        mesh=aic.MeshModel(
            nodes=nodes, quads=quads, tris={},
            n_top={7, 8, 9}, n_bottom={1, 2, 3, 10, 15}, n_pin={1},
            hanging_ties=[(12, 4, 5, (1, 2, 3)), (17, 5, 6, (1, 2, 3))],
        ),
    )

    drv = NativeAbaqusBackend(OUT_PKG_ROOT)
    # Build two coupled-parity artifacts under G0_exp5_r1_restart_parity_v1: A6EXECMODE=2 RESTART continuing from 1429277 Step 1 Inc 1 -> u2=0.00205 mm
    pkg_dir = OUT_PKG_ROOT / "G0_exp5_r1_restart_parity_v1"
    if pkg_dir.exists():
        shutil.rmtree(pkg_dir)
    info = drv.build_native_step_package(
        st_g0,
        job_name="PK_EXP5R1_PATCH_RESTART_V1",
        remote_run_dir="/scratchtemp/pr21vyci/runs/mode1_exp5r1_restart_parity_v1",
        operation_id="NB_RESTART_QUAL_G0_EXP5R1_V1",
        u2_target_mm=0.00205,
        mode="RESTART",
        restart_read={
            "step": 1, "inc": 1, "u2_target_mm": 0.00205,
            "pred_job": "PK_EXP5R1_PATCH_EQ_Q1",
            "pred_dir": "/scratchtemp/pr21vyci/runs/mode1_exp5r1_patch_eq_q1_solve/attempts/pk_exp5r1_patch_eq_q1_1429277.mmaster02",
            "pred_reservation": "RES-M1G0-EXP5R1-PATCH-SOLVE-0001",
            "pred_snapshot_sha256": sha256_upper(pred_bin),
            "pred_receipt_sha256": sha256_upper(pred_rcpt),
        },
        l0_mm=0.0500,
        walltime_hours=1,
        package_dirname="G0_exp5_r1_restart_parity_v1",
    )
    meta = {
        "schema": "EXP_V5_R1_NATIVE_RESTART_PARITY_PACKAGE_V1",
        "purpose": "Minimum 18-node/10-elem native EXP_V5_R1 A6EXECMODE=2 RESTART parity qualification against 1429277.mmaster02 (~18s walltime, 100% independent of 1429337.mmaster02).",
        "predecessor_job": "1429277.mmaster02",
        "predecessor_reservation": "RES-M1G0-EXP5R1-PATCH-SOLVE-0001",
        "predecessor_receipt_sha256": sha256_upper(pred_rcpt),
        "predecessor_snapshot_sha256": sha256_upper(pred_bin),
        "uel_sha256": EXP_V5_R1_SHA256,
        "independent_of_1429337": True,
        "execution_status": "READY_FOR_INDEPENDENT_REVIEW_0_PBS_SUBMITTED",
        "stages": info["stages"],
    }
    (pkg_dir / "RESTART_PARITY_PACKAGE_SUMMARY.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return meta


if __name__ == "__main__":
    print(json.dumps(build_g0_r1_restart_parity_package(), indent=2))
