#!/usr/bin/env python3
"""Native Abaqus EXP_V5_R1 Lane B Adapter, Output Parser, and Restart-Parity Package Builder.

Bridges adaptive_increment_controller.py to native Abaqus 2023 + EXP_V5_R1 (40D3803C...)
while preserving fail-closed safety: zero unapproved qsub invocations, zero modifications to
scripts/hpc/, frozen UEL CE8D5EDC, or EXP_V5_R1 Fortran source.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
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


def _failed_native_trial(
    reason: str,
    *,
    u_ext_mm: float = 0.0,
    internal_increments: int = 0,
    internal_iters: int = 0,
    internal_cutbacks: int = 0,
    diagnostics: Optional[Dict[str, Any]] = None,
) -> aic.TrialStepResult:
    return aic.TrialStepResult(
        converged=False,
        u_ext_mm=float(u_ext_mm),
        u_disp={},
        d_node={},
        d_elem={},
        gp_h={},
        rf2_kN=0.0,
        rf2_top_kN=0.0,
        rf2_bot_kN=0.0,
        e_elastic_kNmm=0.0,
        e_fracture_kNmm=0.0,
        mech_free_res_kN=float("inf"),
        phase_kkt_res_kNmm=float("inf"),
        internal_increments=internal_increments,
        internal_iters=internal_iters,
        internal_cutbacks=internal_cutbacks,
        failure_reason=reason,
        failure_diagnostics=diagnostics or {},
    )


@dataclass(frozen=True)
class ModelPhysicsSpec:
    """Authenticated model-specific constitutive & boundary specification parsed from .inp (R4-04)."""
    e_gpa: float
    nu: float
    gc_kn_mm: float
    l0_mm: float
    k_res: float
    fix_top_u1: bool
    source_inp: Optional[str] = None


def load_model_physics_spec_from_inp(inp_path: Path) -> ModelPhysicsSpec:
    """Parse exact E_GPa, nu, Gc, l0, k_res and top U1 BC flag from an Abaqus EXP_V5_R1 .inp deck."""
    lines = inp_path.read_text(encoding="utf-8", errors="replace").splitlines()
    props: Optional[List[float]] = None
    in_bnd = False
    fix_top_u1 = False
    for i, ln in enumerate(lines):
        up = ln.strip().upper()
        if up.startswith("*UEL PROPERTY"):
            for j in range(i + 1, min(i + 6, len(lines))):
                raw = lines[j].strip()
                if not raw or raw.startswith("*"):
                    continue
                vals = [float(tok.strip()) for tok in raw.split(",") if tok.strip()]
                if len(vals) >= 5:
                    props = vals[:5]
                    break
            if props is not None:
                continue
        if up.startswith("*BOUNDARY"):
            in_bnd = True
            continue
        if up.startswith("*"):
            in_bnd = False
            continue
        if in_bnd and "N_TOP" in up:
            toks = [t.strip() for t in up.split(",")]
            if len(toks) >= 2 and toks[1] in ("1", "1-1"):
                fix_top_u1 = True
    if props is None:
        raise ValueError(f"Could not parse *UEL PROPERTY constants from {inp_path}")
    # EXP_V5_R1 PROPS(1..5) exact Fortran order: (E_L0, E_GC, E_MOD, E_NU, E_K)
    l0_mm, gc_kn_mm, e_gpa, nu, k_res = (float(props[i]) for i in range(5))
    if not (1.0 <= e_gpa <= 10000.0 and 0.0 < nu < 0.5 and gc_kn_mm > 0.0 and l0_mm > 0.0 and k_res > 0.0):
        raise ValueError(
            f"Unphysical EXP_V5_R1 *UEL PROPERTY order in {inp_path}: "
            f"(l0={l0_mm}, gc={gc_kn_mm}, E={e_gpa}, nu={nu}, k={k_res})"
        )
    return ModelPhysicsSpec(
        e_gpa=e_gpa,
        nu=nu,
        gc_kn_mm=gc_kn_mm,
        l0_mm=l0_mm,
        k_res=k_res,
        fix_top_u1=fix_top_u1,
        source_inp=str(inp_path),
    )


def _parse_msg_accepted_commits(msg_path: Path) -> List[Tuple[int, int, int, int, float, float]]:
    pat = re.compile(
        r"A6-EXP_V1:\s*accepted increment committed,\s*step=\s*(\d+)\s*inc=\s*(\d+)\s*"
        r"nnode=\s*(\d+)\s*nelem=\s*(\d+)\s*d_lb_viol=\s*([+-]?\S+)\s*d_ub_viol=\s*([+-]?\S+)"
    )
    out: List[Tuple[int, int, int, int, float, float]] = []
    for ln in msg_path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = pat.search(ln)
        if m:
            out.append((
                int(m.group(1)),
                int(m.group(2)),
                int(m.group(3)),
                int(m.group(4)),
                float(m.group(5)),
                float(m.group(6)),
            ))
    return out


def parse_native_evidence_dir_to_trial(
    evidence_dir: Path,
    mesh: aic.MeshModel,
    *,
    prev_state: Optional[aic.CommittedState] = None,
    physics_spec: Optional[ModelPhysicsSpec] = None,
    inp_path: Optional[Path] = None,
    obstacle_path: Optional[Path] = None,
    expected_job_name: Optional[str] = None,
    expected_u2_mm: Optional[float] = None,
    expected_u2_tol_mm: float = 5.0e-5,
    expected_step: Optional[int] = None,
    expected_inc: Optional[int] = None,
    require_msg_commits: bool = True,
    enforce_coupled_gates: bool = True,
) -> aic.TrialStepResult:
    """Fail-closed parser & authenticator for cluster EXP_V5_R1 native output (closes R4-03 & R4-04)."""
    u_fallback = float(prev_state.u_ext_mm) if prev_state else 0.0
    if physics_spec is None:
        if inp_path is not None and inp_path.is_file():
            physics_spec = load_model_physics_spec_from_inp(inp_path)
        else:
            cand_inps = sorted(evidence_dir.glob("*.inp"))
            if cand_inps:
                physics_spec = load_model_physics_spec_from_inp(cand_inps[0])
    if physics_spec is None:
        return _failed_native_trial("MISSING_MODEL_PHYSICS_SPEC", u_ext_mm=u_fallback)

    bin_path = evidence_dir / "cb_committed_state_v3.bin"
    rcpt_path = evidence_dir / "cb_hold_receipt_v3.manifest"
    csv_path = evidence_dir / "uel_energy_balance.csv"
    odb_path = evidence_dir / "odb_extract.json"
    dat_files = sorted(evidence_dir.glob("*.dat"))
    sta_files = sorted(evidence_dir.glob("*.sta"))
    msg_files = sorted(evidence_dir.glob("*.msg"))
    if not (bin_path.is_file() and rcpt_path.is_file() and csv_path.is_file() and odb_path.is_file() and dat_files and sta_files):
        return _failed_native_trial(f"INCOMPLETE_NATIVE_EVIDENCE_DIR:{evidence_dir.name}", u_ext_mm=u_fallback)

    exec_records = sorted(evidence_dir.glob("*_exec_record.json"))
    if exec_records:
        try:
            er = json.loads(exec_records[0].read_text(encoding="utf-8"))
        except Exception as exc:
            return _failed_native_trial(f"MALFORMED_EXEC_RECORD:{exc}", u_ext_mm=u_fallback)
        if int(er.get("returncode", -1)) != 0:
            return _failed_native_trial(
                f"EXEC_RECORD_NONZERO_RC:{er.get('returncode')}",
                u_ext_mm=u_fallback,
                diagnostics={"exec_record": er},
            )

    dat_txt = dat_files[0].read_text(encoding="utf-8", errors="replace")
    sta_txt = sta_files[0].read_text(encoding="utf-8", errors="replace")
    if "ANALYSIS COMPLETE" not in dat_txt:
        return _failed_native_trial("DAT_MISSING_ANALYSIS_COMPLETE_BANNER", u_ext_mm=u_fallback)
    if "THE ANALYSIS HAS COMPLETED SUCCESSFULLY" not in sta_txt:
        return _failed_native_trial("STA_MISSING_COMPLETED_SUCCESSFULLY_BANNER", u_ext_mm=u_fallback)
    if "***ERROR" in dat_txt:
        return _failed_native_trial("DAT_CONTAINS_ABAQUS_ERROR", u_ext_mm=u_fallback)

    try:
        snap = g0_audit.parse_fortran_snapshot_bin(bin_path)
    except Exception as exc:
        return _failed_native_trial(f"SNAPSHOT_PARSE_ERROR:{exc}", u_ext_mm=u_fallback)
    if not bool(snap.get("imix8_digest_verified")):
        return _failed_native_trial("SNAPSHOT_IMIX8_DIGEST_MISMATCH", u_ext_mm=u_fallback)

    rcpt = g0_audit.parse_receipt_manifest(rcpt_path)
    if str(snap.get("digest")) != str(rcpt.get("digest")):
        return _failed_native_trial("RECEIPT_SNAPSHOT_DIGEST_MISMATCH", u_ext_mm=u_fallback)
    if expected_job_name is not None and rcpt.get("hold_job") != expected_job_name:
        return _failed_native_trial(
            f"JOB_NAME_MISMATCH:{rcpt.get('hold_job')}!={expected_job_name}", u_ext_mm=u_fallback
        )

    nn = len(mesh.nodes)
    nphys = len(mesh.quads) + len(mesh.tris)
    if int(snap.get("nnode", -1)) != nn or int(snap.get("nphys_decl", -1)) != nphys:
        return _failed_native_trial(
            f"SNAPSHOT_TOPOLOGY_COUNT_MISMATCH:({snap.get('nnode')},{snap.get('nphys_decl')})!=({nn},{nphys})",
            u_ext_mm=u_fallback,
        )

    ueb_rows = _parse_energy_csv(csv_path)
    odb = json.loads(odb_path.read_text(encoding="utf-8"))
    sta_rows = _parse_sta_rows(sta_files[0])
    dat_incs = g0_audit.parse_dat_increments(dat_files[0])

    all_frames: List[Tuple[int, Dict[str, Any]]] = []
    for s_idx, stp in enumerate(odb.get("steps", []), start=1):
        for fr in stp.get("frames", []):
            if int(fr.get("increment", 0)) > 0:
                all_frames.append((s_idx, fr))
    if not sta_rows or not all_frames or not ueb_rows:
        return _failed_native_trial("EMPTY_STA_ODB_OR_ENERGY_CSV", u_ext_mm=u_fallback)
    if len(all_frames) != len(sta_rows):
        return _failed_native_trial(
            f"ODB_STA_FRAME_COUNT_MISMATCH:{len(all_frames)}!={len(sta_rows)}",
            u_ext_mm=u_fallback,
            internal_increments=len(sta_rows),
        )
    for (s_idx, fr), sr in zip(all_frames, sta_rows):
        if s_idx != int(sr["step"]) or int(fr["increment"]) != int(sr["inc"]):
            return _failed_native_trial(
                f"ODB_STA_STEP_INC_MISMATCH:odb=({s_idx},{fr.get('increment')})!=sta=({sr['step']},{sr['inc']})",
                u_ext_mm=u_fallback,
                internal_increments=len(sta_rows),
            )

    if require_msg_commits:
        if not msg_files:
            return _failed_native_trial("MISSING_MSG_FILE_FOR_COMMIT_AUDIT", u_ext_mm=u_fallback)
        msg_commits = _parse_msg_accepted_commits(msg_files[0])
        if len(msg_commits) != len(sta_rows):
            return _failed_native_trial(
                f"MSG_COMMIT_COUNT_MISMATCH:{len(msg_commits)}!={len(sta_rows)}",
                u_ext_mm=u_fallback,
                internal_increments=len(sta_rows),
            )
        for (_, _, _, _, dlv, duv) in msg_commits:
            if dlv > aic.TOL_IRREV or duv > aic.TOL_IRREV:
                return _failed_native_trial(
                    f"MSG_OBSTACLE_VIOLATION:d_lb_viol={dlv},d_ub_viol={duv}", u_ext_mm=u_fallback
                )
    else:
        msg_commits = _parse_msg_accepted_commits(msg_files[0]) if msg_files else []

    _, last_fr = all_frames[-1]
    last_sr = sta_rows[-1]
    rp_key = next(iter(last_fr["rp_u"]))
    u2_end = float(last_fr["rp_u"][rp_key][1])
    if expected_step is not None and int(last_sr["step"]) != int(expected_step):
        return _failed_native_trial(
            f"TERMINAL_STEP_MISMATCH:{last_sr['step']}!={expected_step}", u_ext_mm=u2_end
        )
    if expected_inc is not None and int(last_sr["inc"]) != int(expected_inc):
        return _failed_native_trial(
            f"TERMINAL_INC_MISMATCH:{last_sr['inc']}!={expected_inc}", u_ext_mm=u2_end
        )
    if expected_u2_mm is not None and abs(u2_end - float(expected_u2_mm)) > float(expected_u2_tol_mm):
        return _failed_native_trial(
            f"TERMINAL_U2_MISMATCH:{u2_end:.8f}!={float(expected_u2_mm):.8f}", u_ext_mm=u2_end
        )

    # Monotonic u2 across chronological accepted frames
    prev_u = -float("inf")
    for _, fr in all_frames:
        uk = float(fr["rp_u"][next(iter(fr["rp_u"]))][1])
        if uk + 1.0e-12 < prev_u:
            return _failed_native_trial("NON_MONOTONIC_NATIVE_U2_FRAMES", u_ext_mm=u2_end)
        prev_u = uk

    rf2_top = float(last_fr["rp_rf"][rp_key][1])
    rf2_bot = float(sum(float(v[1]) for v in last_fr["bot_rf"].values()))
    last_ueb = ueb_rows[-1]
    e_el = float(last_ueb["E_elastic_kNmm"])
    e_fr = float(last_ueb["E_fracture_kNmm"])

    u_fr = last_fr["phys_u"]
    u_disp = {n: (float(u_fr[str(n)][0]), float(u_fr[str(n)][1])) for n in range(1, nn + 1)}

    # Authoritative terminal nodal U3 from .dat + chronological pre-trial obstacle reconstruction (R4-03 / R2-GAP-04)
    term_key = (int(last_sr["step"]), int(last_sr["inc"]))
    if term_key not in dat_incs or len(dat_incs[term_key].get("phys", {})) != nn:
        return _failed_native_trial(f"DAT_MISSING_TERMINAL_U3_TABLE:{term_key}", u_ext_mm=u2_end)
    d_node = {n: float(dat_incs[term_key]["phys"][n][2]) for n in range(1, nn + 1)}

    if prev_state is not None:
        d_lb_running = dict(prev_state.d_lb)
        pre_trial_source = "PREV_STATE_AND_CHRONOLOGICAL_DAT"
    elif obstacle_path is not None and obstacle_path.is_file():
        d_lb_running, _ = g0_audit.parse_obstacle_txt(obstacle_path)
        pre_trial_source = "EXPLICIT_OBSTACLE_FILE_AND_CHRONOLOGICAL_DAT"
    elif (evidence_dir / "cb_obstacle_v1.txt").is_file():
        d_lb_running, _ = g0_audit.parse_obstacle_txt(evidence_dir / "cb_obstacle_v1.txt")
        pre_trial_source = "CB_OBSTACLE_V1_AND_CHRONOLOGICAL_DAT"
    else:
        return _failed_native_trial("MISSING_AUTHENTICATED_PRE_TRIAL_OBSTACLE", u_ext_mm=u2_end)

    # Ratchet d_lb across every strictly earlier accepted .dat increment and check pointwise irreversibility
    for sr_prev in sta_rows[:-1]:
        pk = (int(sr_prev["step"]), int(sr_prev["inc"]))
        if pk in dat_incs and len(dat_incs[pk].get("phys", {})) == nn:
            for n in range(1, nn + 1):
                dv = float(dat_incs[pk]["phys"][n][2])
                if not (dv == dv) or dv < -aic.TOL_IRREV or dv > 1.0 + aic.TOL_IRREV:
                    return _failed_native_trial(
                        f"NATIVE_INTERMEDIATE_BOUNDS_VIOLATED:{pk},node={n},val={dv}", u_ext_mm=u2_end
                    )
                if dv < d_lb_running[n] - aic.TOL_IRREV:
                    return _failed_native_trial(
                        f"NATIVE_INTERMEDIATE_HEALING:{pk},node={n},val={dv},lb={d_lb_running[n]}",
                        u_ext_mm=u2_end,
                    )
                if dv > d_lb_running[n]:
                    d_lb_running[n] = dv
    d_lb_check = dict(d_lb_running)

    for n in range(1, nn + 1):
        val = d_node[n]
        if not (val == val) or val < -aic.TOL_IRREV or val > 1.0 + aic.TOL_IRREV:
            return _failed_native_trial(f"NATIVE_DAMAGE_BOUNDS_VIOLATED:node={n},val={val}", u_ext_mm=u2_end)
        if val < d_lb_check[n] - aic.TOL_IRREV:
            return _failed_native_trial(
                f"NATIVE_OBSTACLE_OR_HEALING_VIOLATION:node={n},val={val},lb={d_lb_check[n]}",
                u_ext_mm=u2_end,
            )

    d_elem: Dict[int, float] = {}
    for eid, conn in mesh.quads.items():
        d_elem[eid] = sum(d_node[n] for n in conn) / 4.0
    for eid, conn in mesh.tris.items():
        d_elem[eid] = sum(d_node[n] for n in conn) / 3.0

    sdv2_rows = last_fr["sdvs"]["SDV2"]
    by_umat: Dict[int, Dict[int, float]] = {}
    for ueid, gpt, val in sdv2_rows:
        by_umat.setdefault(int(ueid), {})[int(gpt)] = float(val)
    sorted_ueids = sorted(by_umat)
    all_phys = sorted(list(mesh.quads) + list(mesh.tris))
    if len(sorted_ueids) != len(all_phys):
        return _failed_native_trial(
            f"ODB_SDV2_ELEM_COUNT_MISMATCH:{len(sorted_ueids)}!={len(all_phys)}", u_ext_mm=u2_end
        )
    gp_h: Dict[Tuple[int, int], float] = {}
    for eid, ueid in zip(all_phys, sorted_ueids):
        n_gp = 4 if eid in mesh.quads else 1
        for g in range(1, n_gp + 1):
            gp_h[(eid, g)] = float(by_umat[ueid][g])

    # Evaluate true model-specific coupled residuals (R4-04)
    tmp_state = aic.CommittedState(
        ext_step=1, remesh_cycle=0, u_ext_mm=u2_end, u_disp=u_disp, d_node=d_node,
        d_elem=d_elem, gp_h=gp_h, d_lb=d_lb_check, d_ub={n: 1.0 for n in range(1, nn + 1)},
        rf2_kN=rf2_top, rf2_top_kN=rf2_top, rf2_bot_kN=rf2_bot,
        e_elastic_kNmm=e_el, e_fracture_kNmm=e_fr, mesh=mesh.clone(),
    )
    be_check = osh.RealStaggeredCase1Backend(
        e_gpa=physics_spec.e_gpa,
        nu=physics_spec.nu,
        gc_kn_mm=physics_spec.gc_kn_mm,
        l0_mm=physics_spec.l0_mm,
        k_res=physics_spec.k_res,
        fix_top_u1=physics_spec.fix_top_u1,
    )
    eq = osh.verify_state_coupled_equilibrium(tmp_state, be_check, trial_obstacle_lb=d_lb_check)

    total_iters = sum(int(r["total_iter"]) for r in sta_rows)
    max_it_inc = max(int(r["total_iter"]) for r in sta_rows)
    total_cuts = sum(int(r["attempts"]) - 1 for r in sta_rows)
    subrecs = [
        {
            "cutback_pass": 0,
            "n_sub": len(all_frames),
            "substep_index": i + 1,
            "step": int(sr["step"]),
            "inc": int(sr["inc"]),
            "u_mm": float(fr["rp_u"][next(iter(fr["rp_u"]))][1]),
            "iters": int(sr["total_iter"]),
            "accepted": True,
            "pass_completed": True,
            "in_final_accepted_pass": True,
            "rf2_kN": float(fr["rp_rf"][next(iter(fr["rp_rf"]))][1]),
        }
        for i, ((_, fr), sr) in enumerate(zip(all_frames, sta_rows))
    ]
    e_el_diff = abs(e_el - float(eq["e_elastic_kNmm"]))
    e_fr_diff = abs(e_fr - float(eq["e_fracture_kNmm"]))
    rf_diff = abs(rf2_top - float(eq["rf2_top_kN"]))
    e_el_parity_pass = e_el_diff <= 1.0e-6 * max(1.0, abs(e_el))
    e_fr_parity_pass = e_fr_diff <= 1.0e-6 * max(1.0, abs(e_fr))
    rf_parity_pass = rf_diff <= 1.0e-5 * max(1.0, abs(rf2_top))
    if enforce_coupled_gates and (
        not eq["mech_pass"]
        or not eq["kkt_pass"]
        or not eq["global_rf_pass"]
        or not e_el_parity_pass
        or not e_fr_parity_pass
        or not rf_parity_pass
    ):
        return _failed_native_trial(
            f"COUPLED_RESIDUAL_GATE_FAILED:mech={eq['mech_pass']},kkt={eq['kkt_pass']},"
            f"rf={eq['global_rf_pass']},eel_par={e_el_parity_pass},efr_par={e_fr_parity_pass},rf_par={rf_parity_pass}",
            u_ext_mm=u2_end,
            internal_increments=len(sta_rows),
            internal_iters=total_iters,
            internal_cutbacks=total_cuts,
            diagnostics={
                "coupled_audit": eq,
                "physics_spec": physics_spec.__dict__,
                "native_vs_recomputed_diffs": {
                    "e_el_diff_kNmm": e_el_diff,
                    "e_fr_diff_kNmm": e_fr_diff,
                    "rf2_top_diff_kN": rf_diff,
                },
            },
        )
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
            "native_snap_inc": snap.get("inc"),
            "imix8_digest_verified": bool(snap.get("imix8_digest_verified")),
            "msg_commit_count": len(msg_commits),
            "pre_trial_obstacle_source": pre_trial_source,
            "physics_spec": physics_spec.__dict__,
            "coupled_audit": eq,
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
                # Stage & SHA-256 verify predecessor Abaqus restart files + committed state before launching Abaqus
                pred_hashes = restart_read.get("pred_file_sha256", {}) if restart_read else {}
                ptxt = pbs_p.read_text(encoding="utf-8")
                chk_lines = [
                    f'PRED_DIR="{pred_dir}"',
                    f'PRED_JOB="{pred_job}"',
                    'if [[ ! -f "${RUN_DIR}/M1_G0_DC_BINDING.json" ]] && [[ ! -f "${ATTEMPT_DIR}/M1_G0_DC_BINDING.json" ]]; then echo "MISSING_M1_G0_DC_BINDING_PRELAUNCH" >&2; exit 89; fi'
                    if is_dc else '# Stage-2 restart pre-check',
                    'for EXT in res mdl stt prt odb abq pac sel; do',
                    '    if [[ -f "${PRED_DIR}/${PRED_JOB}.${EXT}" ]]; then cp -p "${PRED_DIR}/${PRED_JOB}.${EXT}" "${ATTEMPT_DIR}/${PRED_JOB}.${EXT}"; fi',
                    'done',
                    'cp -p "${PRED_DIR}/cb_hold_receipt_v3.manifest" "${ATTEMPT_DIR}/cb_hold_receipt_v3.manifest"',
                    'cp -p "${PRED_DIR}/cb_committed_state_v3.bin" "${ATTEMPT_DIR}/cb_committed_state_v3.bin"',
                ]
                for fname, fhex in sorted(pred_hashes.items()):
                    chk_lines.append(
                        f'if [[ "$(sha256sum "${{ATTEMPT_DIR}}/{fname}" | awk \'{{print $1}}\')" != "{fhex.lower()}" ]]; then echo "PRED_SHA_MISMATCH:{fname}" >&2; exit 87; fi'
                    )
                stage_pred = "\n".join(chk_lines) + "\n"
                ptxt = ptxt.replace('cd "${ATTEMPT_DIR}"\n', stage_pred + 'cd "${ATTEMPT_DIR}"\n')
                ptxt = ptxt.replace(
                    f'input="{inp_path.name}" ',
                    f'input="{inp_path.name}" oldjob="{pred_job}" ',
                )
                pbs_p.write_bytes(ptxt.replace("\r\n", "\n").encode("utf-8"))
                pbs_sha = sha256_lower(pbs_p)
            assert b"\r" not in pbs_p.read_bytes(), f"CRLF detected in PBS script: {pbs_p}"
            files = {
                inp_path.name: dstats["inp_sha256"],
                self.uel_path.name: sha256_lower(sdir / self.uel_path.name),
                "job_notifications.sh": sha256_lower(sdir / "job_notifications.sh"),
                "n2_execution_guard.py": sha256_lower(sdir / "n2_execution_guard.py"),
                pbs_name: pbs_sha,
            }
            files.update(csum["contract_files"])
            man_name = f"M1_{jid}_MANIFEST.json"
            try:
                man_rel = str((sdir / man_name).relative_to(REPO_ROOT)).replace("\\", "/")
            except ValueError:
                man_rel = str(sdir / man_name).replace("\\", "/")
            qsub_cmd = (
                f'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 '
                f'-RemoteCommand "qsub -q entry_imfdfkmq {rdir_stage}/{pbs_name}"'
            )
            qsub_cmd_sha = hashlib.sha256(qsub_cmd.encode("utf-8")).hexdigest().lower()
            ctrl_entry = (
                f'powershell -NoProfile -ExecutionPolicy Bypass -File .\\scripts\\hpc\\Invoke-Mode1Execution.ps1 '
                f'-ManifestPath {man_rel}'
            )
            job_purpose = (
                f"EXP_V5_R1 {mode} Stage-1 DATACHECK ({jid}): verify Abaqus 2023 datacheck, obstacle/predecessor binding, and zero errors"
                if is_dc else
                f"EXP_V5_R1 {mode} Stage-2 SOLVE ({jid}): execute qualified native restart/donor solve and verify coupled equilibrium, bounds, and irreversibility"
            )
            acc_str = (
                "Stage-1 DC Exit 0 + ANALYSIS DATACHECK COMPLETE + G0_EXP5_DATACHECK_RECEIPT passed=true + zero Abaqus errors"
                if is_dc else
                "Stage-2 SOLVE Exit 0 + ANALYSIS COMPLETE + fail-closed parser/IMIX8/coupled equilibrium/bounds/irreversibility PASS"
            )
            man = {
                "adapter": "mode1-exp-v5-g0-patch-v1",
                "batch_name": f"M1_{jid}",
                "scientific_scope": "MODE1",
                "technical_stage": "C1-2",
                "campaign_id": "METHOD_C_LANE_B_NATIVE_V1",
                "operation_id": f"{operation_id}_{role.upper()}",
                "g0_qualification_contract": f"{jid}_EXACT_BINDING_V1",
                "stage": (1 if is_dc else 2),
                "stage_kind": ("HOLD_DATACHECK" if is_dc else "PATCH_SOLVE"),
                "stage_job_name": jid,
                "remote_run_dir": rdir_stage,
                "controller_entrypoint": ctrl_entry,
                "direct_qsub_prohibited": True,
                "purpose": job_purpose,
                "acceptance": acc_str,
                "acceptance_criteria": [acc_str],
                "max_submissions": 1,
                "automatic_retry": False,
                "uel_source": EXP_V5_R1_REL,
                "uel_sha256": EXP_V5_R1_SHA256,
                "uel_content_anchor_sha256": EXP_V5_R1_ANCHOR,
                "launched_deck_sha256": dstats["inp_sha256"].upper(),
                "canonical_mesh_sha256": csum["mesh_sha256"],
                "nphys": csum["nphys"],
                "nnode": csum["nnode"],
                "schema": "A6CBSTATE_v3",
                "marker_bytes": 4,
                "attempt_id": f"{jid.lower()}-0001",
                "auth_id": f"{jid}-AUTH-0001",
                "reservation_id": f"RES-{jid}-0001",
                "contract_summary": csum,
                "files": files,
                "jobs": [{
                    "id": jid, "job_kind": ("DATACHECK" if is_dc else "SOLVE"),
                    "execution_mode": ("DATACHECK" if is_dc else "SOLVE"),
                    "datacheck": f"{job_name}_DC.dat", "input": inp_path.name,
                    "user_subroutine": self.uel_path.name, "pbs": pbs_name,
                    "command": qsub_cmd,
                    "command_sha256": qsub_cmd_sha,
                    "cpus": 1, "memory_gb": 16, "walltime_hours": (1 if is_dc else walltime_hours),
                    "queue": "entry_imfdfkmq", "execution": "single-rank serial",
                    "mpi": False, "smp": False, "depends_on": [],
                    "max_submissions": 1, "purpose": job_purpose,
                }],
            }
            (sdir / man_name).write_text(json.dumps(man, indent=2) + "\n", encoding="utf-8")
            out["stages"][role] = {"manifest": man_rel, "manifest_sha256": sha256_upper(sdir / man_name), "inp_sha256": dstats["inp_sha256"].upper(), "pbs_sha256": pbs_sha.upper()}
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
    pred_file_hashes = {
        "PK_EXP5R1_PATCH_EQ_Q1.res": "89777FB32FE652AC74CAE09F703DBDB295DE5E273234A7ED41CEF0EDDCE51975",
        "PK_EXP5R1_PATCH_EQ_Q1.mdl": "D9AECF8E262782A71B2D9203C9AA4F7051D9C94A32F3DF409A61DDA17DE0233D",
        "PK_EXP5R1_PATCH_EQ_Q1.stt": "E060368BE13A480934CD5E8B289C9A1A95BF1B16A37A16D82BCF2C961766F167",
        "PK_EXP5R1_PATCH_EQ_Q1.prt": "2DE26ED86A75E64ABC5CCCC70B6839AD4BAD9D765E0A66E210C93A2BD14BC1A1",
        "PK_EXP5R1_PATCH_EQ_Q1.odb": "95C1DD2772280015E25F8D0596B263BD6B9FA87CE0FA9D43785715810FCCA3B0",
        "cb_hold_receipt_v3.manifest": sha256_upper(pred_rcpt),
        "cb_committed_state_v3.bin": sha256_upper(pred_bin),
    }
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
            "pred_file_sha256": pred_file_hashes,
        },
        l0_mm=0.0500,
        walltime_hours=1,
        package_dirname="G0_exp5_r1_restart_parity_v1",
    )
    meta = {
        "schema": "EXP_V5_R1_NATIVE_RESTART_PARITY_PACKAGE_V1",
        "purpose": "Minimum 18-node/10-elem native EXP_V5_R1 A6EXECMODE=2 RESTART parity qualification against 1429277.mmaster02 (Stage-1 DC checks restart syntax; Stage-2 requires matched uninterrupted *STATIC baseline).",
        "predecessor_job": "1429277.mmaster02",
        "predecessor_reservation": "RES-M1G0-EXP5R1-PATCH-SOLVE-0001",
        "predecessor_receipt_sha256": sha256_upper(pred_rcpt),
        "predecessor_snapshot_sha256": sha256_upper(pred_bin),
        "predecessor_abaqus_file_sha256": pred_file_hashes,
        "uel_sha256": EXP_V5_R1_SHA256,
        "independent_of_1429337": True,
        "execution_status": "READY_FOR_INDEPENDENT_REVIEW_0_PBS_SUBMITTED",
        "stages": info["stages"],
    }
    (pkg_dir / "RESTART_PARITY_PACKAGE_SUMMARY.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return meta


if __name__ == "__main__":
    print(json.dumps(build_g0_r1_restart_parity_package(), indent=2))
