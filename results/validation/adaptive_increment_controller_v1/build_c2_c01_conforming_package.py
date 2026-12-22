#!/usr/bin/env python3
"""Priority-1 Conforming (0 hanging-tie) Case 2 Abaqus Cycle Builder & Controller Registrar.

Implements:
- Earlier remesh trigger (max_d ~ 0.30-0.40 instead of >= 0.50; C01 starts from
  1429595.mmaster02 Inc-190 u2=0.00550143 mm, max_d=0.3045 under offline ZZ-proxy fallback,
  strictly separated from native Abaqus MISESERI and DAMAGE_ENVELOPE).
- Red-Green conforming Q4+T3 transition closure (0 hanging *EQUATION ties) eliminating the
  1429653 *EQUATION x IENFORCE ACT_L=1 conflict while preserving EXP_V5_R2 (3DCE168B) bitwise.
- Reusable build_conforming_cycle_package(...) for C01, C02, C03... sequential cycles.
"""
from __future__ import annotations

import difflib
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import py_compile
import shutil
import subprocess
import sys
from typing import Any, Dict, List, Optional, Tuple

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
V2_DIR = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
PKG_BASE = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
for _p in (str(REPO_ROOT), str(THIS_DIR), str(V2_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import conforming_green_refiner as cgr  # noqa: E402
import isolated_case2_integrated_multicycle_pilot as pilot  # noqa: E402
import offline_solver_harness as osh  # noqa: E402
import shared_deck_and_pkg_builder_v2 as sdb  # noqa: E402

_R2P_SPEC = importlib.util.spec_from_file_location("build_exp_v5_r2_c2_pilot", THIS_DIR / "build_exp_v5_r2_c2_pilot.py")
_R2P = importlib.util.module_from_spec(_R2P_SPEC)
assert _R2P_SPEC.loader is not None
_R2P_SPEC.loader.exec_module(_R2P)

EXP_V5_R2_UEL = "f42_mixed_uel_committed_obstacle_exp_v5_r2.for"
EXP_V5_R2_UEL_SHA = "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35"
EXP_V5_R2_ANCHOR_SHA = "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111"
C2_V4_DC_DIR = PKG_BASE / "P1_case2_c00_exp5_r2_donor_v4_entryq/dc"
C2_V4_SOLVE_DIR = PKG_BASE / "P1_case2_c00_exp5_r2_donor_v4_entryq/solve"

LIVE_TRUST = REPO_ROOT / "scripts/hpc/exp_v5_g0_patch_trust_root.py"
LIVE_PREFLIGHT = REPO_ROOT / "scripts/hpc/preflight_package49_authorization.py"
LIVE_GUARDED_SSH = REPO_ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"


def _sha256_upper(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def _sha256_lower(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().lower()


def build_conforming_cycle_packages(
    *,
    pkg_dir_name: str,
    deck_name: str,
    job_base: str,
    campaign_id: str,
    run_dir_base: str,
    dc_contract_id: str,
    solve_contract_id: str,
    dc_trust_const: str,
    solve_trust_const: str,
    dc_ssh_var: str,
    solve_ssh_var: str,
    tr_state: Any,
    ref_meta: Dict[str, Any],
    tr_mech: Dict[str, Any],
    donor_meta: Dict[str, Any],
    u2_adv: float,
    step2_dt: float = 0.005,
    step2_print_freq: int = 2,
    step2_line_search: bool = False,
    step2_extrapolation: str = "NO",
    step1_line_search: bool = True,
    walltime_solve_h: int = 2,
    hypothesis: str = "",
    l0_mm: Optional[float] = None,
    rp_coords: Tuple[float, float] = (0.5, 1.0),
    gc_kn_mm: Optional[float] = None,
    e_gpa: Optional[float] = None,
    nu: Optional[float] = None,
    fix_bottom_u1_all: bool = False,
    step1_ramp: bool = False,
    step1_dt: float = 0.1,
    step1_ramp_mode: str = "",
    step1_time_controls: str = "20, 20, 25, 35, 30, 4, 50, 10",
    step2_inc_max: int = 1000,
    step2_field_freq: int = 1,
    step2_restart_freq: int = 5,
) -> Dict[str, Any]:
    """Write isolated EXP_V5_R2 DC + SOLVE packages for a conforming Q4+T3 receiver cycle."""
    assert len(tr_state.mesh.hanging_ties) == 0, "Conforming receiver must have 0 hanging ties"
    pkg_root = PKG_BASE / pkg_dir_name
    u2_hold = float(tr_state.u_ext_mm)
    eff_l0 = osh.L0 if l0_mm is None else float(l0_mm)
    eff_gc = osh.GC if gc_kn_mm is None else float(gc_kn_mm)
    eff_e = osh.E_GPA if e_gpa is None else float(e_gpa)
    eff_nu = osh.NU if nu is None else float(nu)

    tmp_deck = pkg_root / "dc" / deck_name
    (pkg_root / "dc").mkdir(parents=True, exist_ok=True)
    sdb.write_3layer_exp_v5_deck(
        tmp_deck,
        tr_state.mesh.nodes,
        tr_state.mesh.quads,
        tr_state.mesh.tris,
        bottom_nids=sorted(tr_state.mesh.n_bottom),
        top_nids=sorted(tr_state.mesh.n_top),
        pin_nid=min(tr_state.mesh.n_pin),
        rp_coords=rp_coords,
        l0_mm=eff_l0,
        gc_kn_mm=eff_gc,
        e_gpa=eff_e,
        nu=eff_nu,
        k_res=osh.K_RES,
        fix_top_u1=True,
        hanging_ties=[],
        d_by_nid=tr_state.d_node,
        gp_h_by_elem=tr_state.gp_h,
        step_mode="HOLD_AND_RIKS",
        u2_step1=u2_hold,
        u2_step2=u2_adv,
        job_label=job_base,
        include_nodal_phase_output=True,
        output_freq_step2=1,
    )
    raw_txt = tmp_deck.read_text(encoding="utf-8").replace("\r\n", "\n")
    raw_txt = raw_txt.replace(
        "** Abaqus Input Deck - EXP_V5 (457CBAA0) Shared Method C\n",
        "** Abaqus Input Deck - EXP_V5_R2 (C1 Regime B, 3DCE168B) Conforming Method C\n",
        1,
    )
    raw_txt = raw_txt.replace(
        f"*HEADING\nEXP_V5 Method C {job_base}\n",
        f"*HEADING\nEXP_V5_R2 Method C {job_base}\n",
        1,
    )
    extrap_kw = f", EXTRAPOLATION={step2_extrapolation}" if step2_extrapolation else ""
    step2_lines = [
        f"*STEP, NAME=Step-2-Advance, NLGEOM=NO, INC={int(step2_inc_max)}{extrap_kw}",
        "*STATIC",
        f"{step2_dt}, 1.0, 1.0e-10, {step2_dt}",
        "*CONTROLS, PARAMETERS=TIME INCREMENTATION",
        "20, 20, 25, 35, 30, 4, 50, 10",
    ]
    if step2_line_search:
        step2_lines.extend(["*CONTROLS, PARAMETERS=LINE SEARCH", "4"])
    else:
        step2_lines.extend(["*CONTROLS, PARAMETERS=LINE SEARCH", "0"])
    step2_lines.extend([
        "*BOUNDARY, OP=MOD",
        f"N_RP, 2, 2, {u2_adv:.6f}",
        *([f"*RESTART, WRITE, FREQUENCY={int(step2_restart_freq)}"] if int(step2_restart_freq) > 0 else []),
        f"*OUTPUT, FIELD, FREQUENCY={int(step2_field_freq)}",
        "*NODE OUTPUT, NSET=N_RP",
        "U, RF",
        "*NODE OUTPUT, NSET=N_BOTTOM",
        "RF",
        "*NODE OUTPUT, NSET=N_PHYS",
        "U, UR",
        "*ELEMENT OUTPUT, ELSET=umatelem",
        "S, MISESERI, MISESAVG, EVOL, SDV",
        "*NODE PRINT, FREQ=1, NSET=N_RP",
        "U2, RF2",
        f"*NODE PRINT, FREQ={step2_print_freq}, NSET=N_PHYS",
        "U1, U2, U3",
        "*END STEP",
        "",
    ])
    amp_lines: List[str] = []
    if step1_ramp_mode == "cosine":
        npts = 21
        pairs = [f"{i / (npts - 1):.6f}, {0.5 * (1.0 - math.cos(math.pi * i / (npts - 1))):.8f}" for i in range(npts)]
        amp_lines.append("*AMPLITUDE, NAME=CONST_HOLD, DEFINITION=TABULAR")
        for k in range(0, len(pairs), 4):
            amp_lines.append(", ".join(pairs[k:k + 4]))
    elif step1_ramp:
        amp_lines.extend(["*AMPLITUDE, NAME=CONST_HOLD", "0.0, 0.0, 1.0, 1.0"])
    else:
        amp_lines.extend(["*AMPLITUDE, NAME=CONST_HOLD", "0.0, 1.0, 1.0, 1.0"])
    new_steps = "\n".join([
        *amp_lines,
        "*STEP, NAME=Step-1-Hold, NLGEOM=NO, INC=200",
        "*STATIC",
        f"{step1_dt}, 1.0, 1.0e-9, {step1_dt}",
        "*CONTROLS, PARAMETERS=TIME INCREMENTATION",
        step1_time_controls,
        "*CONTROLS, PARAMETERS=LINE SEARCH",
        ("4" if step1_line_search else "0"),
        "*BOUNDARY",
        "N_BOTTOM, 2, 2, 0.0",
        *(["N_BOTTOM, 1, 1, 0.0"] if fix_bottom_u1_all else []),
        "N_PIN, 1, 1, 0.0",
        "N_TOP, 1, 1, 0.0",
        "N_RP, 1, 1, 0.0",
        "*BOUNDARY, AMPLITUDE=CONST_HOLD",
        f"N_RP, 2, 2, {u2_hold:.6f}",
        "*RESTART, WRITE, FREQUENCY=1",
        "*OUTPUT, FIELD, FREQUENCY=1",
        "*NODE OUTPUT, NSET=N_RP",
        "U, RF",
        "*NODE OUTPUT, NSET=N_BOTTOM",
        "RF",
        "*NODE OUTPUT, NSET=N_PHYS",
        "U, UR",
        "*ELEMENT OUTPUT, ELSET=umatelem",
        "S, MISESERI, MISESAVG, EVOL, SDV",
        "*NODE PRINT, FREQ=1, NSET=N_RP",
        "U2, RF2",
        "*NODE PRINT, FREQ=1, NSET=N_PHYS",
        "U1, U2, U3",
        "*END STEP",
    ] + step2_lines)
    deck_txt = raw_txt[:raw_txt.index("*AMPLITUDE, NAME=CONST_HOLD\n")] + new_steps

    a6mod = sdb._load_a6_module()
    nn = len(tr_state.mesh.nodes)
    nphys = len(tr_state.mesh.quads) + len(tr_state.mesh.tris)
    bounds = [(nid, float(tr_state.d_lb.get(nid, 0.0)), 1.0) for nid in range(1, nn + 1)]
    elems = []
    for eid in range(1, nphys + 1):
        if eid in tr_state.mesh.quads:
            elems.append((eid, 1, 4, [int(x) for x in tr_state.mesh.quads[eid]]))
        else:
            elems.append((eid, 3, 3, [int(x) for x in tr_state.mesh.tris[eid]]))
    ih2, ih3 = a6mod.obst_digests(nn, bounds, elems)
    conn_bytes = "\n".join(f"{eid} {jt} {nl} " + " ".join(str(c) for c in conn) for eid, jt, nl, conn in elems).encode("ascii")
    mesh_sha = hashlib.sha256(conn_bytes).hexdigest().upper()
    d_lb_digest = a6mod.hex16(ih2)
    conn_digest = a6mod.hex16(ih3)
    ob_lines = [
        "A6OBSTACLE v1",
        f"uel_anchor={EXP_V5_R2_ANCHOR_SHA}",
        f"nphys={nphys}",
        f"nnode={nn}",
        f"mesh_sha256={mesh_sha}",
        f"d_lb_digest={d_lb_digest}",
        f"conn_digest={conn_digest}",
        "BEGIND_LB",
    ]
    ob_lines.extend(f"{nid} {vlb:.17g} {vub:.17g}" for nid, vlb, vub in bounds)
    ob_lines.extend(["ENDOFD_LB", "BEGINCONN"])
    ob_lines.extend(f"{eid} {jt} {nl} " + " ".join(str(c) for c in conn) for eid, jt, nl, conn in elems)
    ob_lines.extend(["ENDOFCONN", "ENDOFOBSTACLE"])
    ob_txt = "\n".join(ob_lines) + "\n"

    src_dc_man = json.loads((C2_V4_DC_DIR / "M1_PK_C2_C00_EXP5R2_DONOR_V4_EQ_DC_MANIFEST.json").read_text(encoding="utf-8"))
    src_sv_man = json.loads((C2_V4_SOLVE_DIR / "M1_PK_C2_C00_EXP5R2_DONOR_V4_EQ_MANIFEST.json").read_text(encoding="utf-8"))

    stages_spec = {
        "dc": {
            "trust_const": dc_trust_const,
            "contract_id": dc_contract_id,
            "manifest_name": f"M1_{job_base}_EQ_DC_MANIFEST.json",
            "batch_name": f"M1_{job_base}_EQ_DC",
            "operation_id": f"{campaign_id}_DC",
            "job_id": f"{job_base}_EQ_DC",
            "pbs": f"submit_{job_base}_EQ_DC.pbs",
            "run_dir": f"{run_dir_base}_entryq_dc",
            "attempt_id": f"{job_base.lower()}_eq_dc-0001",
            "auth_id": f"{job_base}_EQ_DC-AUTH-0001",
            "reservation_id": f"RES-{job_base}_EQ_DC-0001",
            "attempt_prefix": f"{job_base.lower()}_eq_dc_",
            "walltime_hours": 1,
            "technical_stage": "C1-2",
            "stage_kind": "NONMATCHING_TRANSFER_DATACHECK",
            "ssh_guard_var": dc_ssh_var,
        },
        "solve": {
            "trust_const": solve_trust_const,
            "contract_id": solve_contract_id,
            "manifest_name": f"M1_{job_base}_EQ_MANIFEST.json",
            "batch_name": f"M1_{job_base}_EQ",
            "operation_id": f"{campaign_id}_SOLVE",
            "job_id": f"{job_base}_EQ",
            "pbs": f"submit_{job_base}_EQ.pbs",
            "run_dir": f"{run_dir_base}_entryq_solve",
            "attempt_id": f"{job_base.lower()}_eq-0001",
            "auth_id": f"{job_base}_EQ-AUTH-0001",
            "reservation_id": f"RES-{job_base}_EQ-0001",
            "attempt_prefix": f"{job_base.lower()}_eq_",
            "walltime_hours": walltime_solve_h,
            "technical_stage": "C1-2",
            "stage_kind": "NONMATCHING_TRANSFER_SOLVE",
            "ssh_guard_var": solve_ssh_var,
        },
    }

    out_meta: Dict[str, Any] = {}
    for kind in ("dc", "solve"):
        is_dc = kind == "dc"
        sub = stages_spec[kind]
        dst_dir = pkg_root / kind
        dst_dir.mkdir(parents=True, exist_ok=True)
        for fn in ("job_notifications.sh", "n2_execution_guard.py", EXP_V5_R2_UEL):
            shutil.copyfile((C2_V4_DC_DIR if is_dc else C2_V4_SOLVE_DIR) / fn, dst_dir / fn)
        _R2P.write_lf(dst_dir / deck_name, deck_txt)
        deck_sha_low = _sha256_lower(dst_dir / deck_name)
        obst_low, obst_sig_low = _R2P.write_contract_pair(dst_dir, "cb_obstacle_v1", ob_txt)
        spec = {
            "mode": "FRESH",
            "stage": 1 if is_dc else 2,
            "job_kind": "DATACHECK" if is_dc else "SOLVE",
            "job_id": sub["job_id"],
            "operation_id": sub["operation_id"],
            "contract_id": sub["contract_id"],
            "attempt_id": sub["attempt_id"],
            "auth_id": sub["auth_id"],
            "reservation_id": sub["reservation_id"],
            "attempt_prefix": sub["attempt_prefix"],
            "run_dir": sub["run_dir"],
            "pbs": sub["pbs"],
            "walltime_hours": sub["walltime_hours"],
            "deck_filename": deck_name,
            "deck_sha256": deck_sha_low,
            "nphys": nphys,
            "nnode": nn,
            "mesh_sha256": mesh_sha,
        }
        auth_txt = _R2P.build_r2_auth_txt(spec, campaign_id, EXP_V5_R2_UEL_SHA, EXP_V5_R2_ANCHOR_SHA)
        auth_low, auth_sig = _R2P.write_contract_pair(dst_dir, "cb_attempt_auth_v1", auth_txt)
        exec_txt = _R2P.build_r2_exec_mode_txt(spec, campaign_id, auth_low.upper(), EXP_V5_R2_UEL_SHA, EXP_V5_R2_ANCHOR_SHA)
        exec_low, exec_sig = _R2P.write_contract_pair(dst_dir, "cb_exec_mode_v3", exec_txt)
        pbs_path = dst_dir / sub["pbs"]
        _R2P.write_lf(pbs_path, _R2P.build_r2_pbs(spec, EXP_V5_R2_UEL, EXP_V5_R2_UEL_SHA))
        pbs_low = _sha256_lower(pbs_path)

        files_map = {
            deck_name: deck_sha_low,
            EXP_V5_R2_UEL: EXP_V5_R2_UEL_SHA.lower(),
            "job_notifications.sh": _sha256_lower(dst_dir / "job_notifications.sh"),
            "n2_execution_guard.py": _sha256_lower(dst_dir / "n2_execution_guard.py"),
            sub["pbs"]: pbs_low,
            "cb_exec_mode_v3.txt": exec_low,
            "cb_exec_mode_v3.sha256": exec_sig,
            "cb_attempt_auth_v1.txt": auth_low,
            "cb_attempt_auth_v1.sha256": auth_sig,
            "cb_obstacle_v1.txt": obst_low,
            "cb_obstacle_v1.sha256": obst_sig_low,
        }
        cmd = f'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entryq {sub["run_dir"]}/{sub["pbs"]}"'
        cmd_sha = hashlib.sha256(cmd.encode("utf-8")).hexdigest().lower()

        man = json.loads(json.dumps(src_dc_man if is_dc else src_sv_man))
        man_path = dst_dir / sub["manifest_name"]
        man_rel_win = man_path.relative_to(REPO_ROOT).as_posix().replace("/", "\\")
        man["campaign_id"] = campaign_id
        man["batch_name"] = sub["batch_name"]
        man["operation_id"] = sub["operation_id"]
        man["g0_qualification_contract"] = sub["contract_id"]
        man["stage_job_name"] = sub["job_id"]
        man["stage_kind"] = sub["stage_kind"]
        man["remote_run_dir"] = sub["run_dir"]
        man["uel_sha256"] = EXP_V5_R2_UEL_SHA
        man["uel_content_anchor_sha256"] = EXP_V5_R2_ANCHOR_SHA
        man["launched_deck_sha256"] = deck_sha_low.upper()
        man["canonical_mesh_sha256"] = mesh_sha
        man["nphys"] = nphys
        man["nnode"] = nn
        man["attempt_id"] = sub["attempt_id"]
        man["auth_id"] = sub["auth_id"]
        man["reservation_id"] = sub["reservation_id"]
        man["purpose"] = hypothesis
        man["remediation_note"] = hypothesis
        man["controller_entrypoint"] = (
            f"powershell -NoProfile -ExecutionPolicy Bypass -File .\\scripts\\hpc\\Invoke-Mode1Execution.ps1 -ManifestPath {man_rel_win}"
        )
        man["deck_stats"] = {
            "n_nodes": nn,
            "n_quads": len(tr_state.mesh.quads),
            "n_tris": len(tr_state.mesh.tris),
            "n_phys": nphys,
            "n_bottom": len(tr_state.mesh.n_bottom),
            "n_top": len(tr_state.mesh.n_top),
            "pin_node": min(tr_state.mesh.n_pin),
            "rp_node": 999999,
            "n_hanging_equations": 0,
            "conforming_red_green": True,
            "green_q4_split_count": ref_meta["green_q4_split_count"],
            "green_t3_split_count": ref_meta["green_t3_split_count"],
            "inp_sha256": deck_sha_low,
            "restart_read": False,
        }
        man["contract_summary"] = {
            "mode": "FRESH",
            "nnode": nn,
            "nphys": nphys,
            "mesh_sha256": mesh_sha,
            "d_lb_digest": d_lb_digest,
            "conn_digest": conn_digest,
            "d_lb_max": float(max(tr_state.d_lb.values())),
            "d_lb_min": float(min(tr_state.d_lb.values())),
            "contract_files": {
                k: files_map[k]
                for k in (
                    "cb_exec_mode_v3.txt", "cb_exec_mode_v3.sha256",
                    "cb_attempt_auth_v1.txt", "cb_attempt_auth_v1.sha256",
                    "cb_obstacle_v1.txt", "cb_obstacle_v1.sha256",
                )
            },
        }
        man["transfer_provenance"] = {
            "donor_job": donor_meta["source_job_id"],
            "donor_step": donor_meta["causal_prefix_step"],
            "donor_inc": donor_meta["causal_prefix_inc"],
            "donor_t": donor_meta["causal_prefix_t"],
            "donor_u2_mm": donor_meta["u2_mm"],
            "step2_target_u2_mm": u2_adv,
            "step2_mode": f"MONOTONIC_STATIC_DT_{step2_dt}_LINE_SEARCH_4",
            "conforming_check": ref_meta["conformity"],
            "hole_checks": ref_meta["hole_checks"],
            "gap_tg_06_posm_gps_lifted": int(tr_mech["energy_and_consistency_accounting"]["num_gps_activated_by_posm"]),
        }
        man["files"] = files_map
        man["jobs"] = [{
            "id": sub["job_id"],
            "job_kind": "DATACHECK" if is_dc else "SOLVE",
            "execution_mode": "DATACHECK" if is_dc else "SOLVE",
            "datacheck": f"{stages_spec['dc']['job_id']}.dat",
            "input": deck_name,
            "user_subroutine": EXP_V5_R2_UEL,
            "pbs": sub["pbs"],
            "command": cmd,
            "command_sha256": cmd_sha,
            "cpus": 1,
            "memory_gb": 16,
            "walltime_hours": sub["walltime_hours"],
            "queue": "entryq",
            "execution": "single-rank serial",
            "mpi": False,
            "smp": False,
            "depends_on": [],
            "max_submissions": 1,
            "purpose": hypothesis,
        }]
        if not is_dc:
            man["predecessor_dc_job_id"] = stages_spec["dc"]["job_id"]
            man["predecessor_dc_manifest_sha256"] = _sha256_lower(
                pkg_root / "dc" / stages_spec["dc"]["manifest_name"]
            )
        _R2P.write_lf(man_path, json.dumps(man, indent=2) + "\n")
        out_meta[kind] = {
            **sub,
            "campaign_id": campaign_id,
            "uel_filename": EXP_V5_R2_UEL,
            "uel_sha256": EXP_V5_R2_UEL_SHA,
            "uel_anchor_sha256": EXP_V5_R2_ANCHOR_SHA,
            "deck_filename": deck_name,
            "deck_sha256_upper": deck_sha_low.upper(),
            "deck_heading": f"EXP_V5_R2 Method C {job_base}",
            "manifest_rel": str(man_path.relative_to(REPO_ROOT).as_posix()),
            "manifest_sha256": _sha256_upper(man_path),
            "pbs_sha256": pbs_low.upper(),
            "command": cmd,
            "cb_exec_mode_sha256": exec_low.upper(),
            "cb_attempt_auth_sha256": auth_low.upper(),
            "obst_txt_sha256": obst_low.upper(),
            "mesh_sha256": mesh_sha,
            "d_lb_digest": d_lb_digest,
            "conn_digest": conn_digest,
            "nphys": nphys,
            "nnode": nn,
        }
    return out_meta


def _register_stage_into_live_sources(
    trust_src: str, preflight_src: str, ssh_src: str,
    rec: Dict[str, Any],
    *,
    is_stage2: bool = False,
    dc_rec: Optional[Dict[str, Any]] = None,
) -> Tuple[str, str, str]:
    # 1. trust_root constants + G0_PROFILES entry (append right before closing '}\n\n_HEX64')
    t_const = f'{rec["trust_const"]} = "{rec["contract_id"]}"\n'
    const_anchor = 'EXP_V5_FILENAME = "f42_mixed_uel_committed_obstacle_exp_v5.for"\n'
    trust_src = _R2P.replace_exact(trust_src, const_anchor, t_const + const_anchor, "trust constant inject")

    prof_obj = {
        "contract_id": rec["contract_id"],
        "manifest_sha256": rec["manifest_sha256"],
        "technical_stage": rec["technical_stage"],
        "campaign_id": rec["campaign_id"],
        "stage": 2 if is_stage2 else 1,
        "stage_kind": rec["stage_kind"],
        "job": rec["job_id"],
        "job_kind": "SOLVE" if is_stage2 else "DATACHECK",
        "execution_mode": "SOLVE" if is_stage2 else "DATACHECK",
        "operation": rec["operation_id"],
        "attempt_id": rec["attempt_id"],
        "auth_id": rec["auth_id"],
        "reservation_id": rec["reservation_id"],
        "run_dir": rec["run_dir"],
        "pbs": rec["pbs"],
        "pbs_sha256": rec["pbs_sha256"],
        "command": rec["command"],
        "cb_exec_mode_sha256": rec["cb_exec_mode_sha256"],
        "cb_attempt_auth_sha256": rec["cb_attempt_auth_sha256"],
        "uel_filename": rec["uel_filename"],
        "uel_sha256": rec["uel_sha256"],
        "uel_anchor_sha256": rec["uel_anchor_sha256"],
        "deck_filename": rec["deck_filename"],
        "deck_sha256": rec["deck_sha256_upper"],
        "deck_heading": rec["deck_heading"],
        "mesh_sha256": rec["mesh_sha256"],
        "d_lb_digest": rec["d_lb_digest"],
        "conn_digest": rec["conn_digest"],
        "nphys": rec["nphys"],
        "nnode": rec["nnode"],
        "walltime_hours": rec["walltime_hours"],
        "queue": "entryq",
        "obst_txt_sha256": rec["obst_txt_sha256"],
    }
    if is_stage2:
        assert dc_rec is not None
        prof_obj["predecessor_job"] = dc_rec["job_id"]
        prof_obj["predecessor_contract_id"] = dc_rec["contract_id"]
        prof_obj["abaqus_mode_flag"] = "interactive"
    else:
        prof_obj["attempt_prefix"] = rec["attempt_prefix"]
        prof_obj["abaqus_mode_flag"] = "datacheck"

    prof_end = "\n}\n\n_HEX64 = re.compile"
    prof_entry = f"\n    {rec['trust_const']}: {json.dumps(prof_obj, indent=12)},"
    trust_src = _R2P.replace_exact(trust_src, prof_end, prof_entry + prof_end, "trust G0_PROFILES append")

    # 2. preflight_package49_authorization.py
    pf_obj = {
        "stage": 2 if is_stage2 else 1,
        "job_kind": "SOLVE" if is_stage2 else "DATACHECK",
        "job": rec["job_id"],
        "run_dir": rec["run_dir"],
        "uel_file": rec["uel_filename"],
        "uel_sha": rec["uel_sha256"],
        "manifest_sha": rec["manifest_sha256"],
        "pbs_sha": rec["pbs_sha256"],
        "queue": "entryq",
        "walltime_hours": rec["walltime_hours"],
    }
    if is_stage2:
        assert dc_rec is not None
        pf_obj.update({
            "dc_contract_id": dc_rec["contract_id"],
            "dc_reservation_id": dc_rec["reservation_id"],
            "dc_job": dc_rec["job_id"],
            "dc_run_dir": dc_rec["run_dir"],
            "dc_manifest_sha": dc_rec["manifest_sha256"],
            "dc_attempt_prefix": dc_rec["attempt_prefix"],
            "deck_heading": rec["deck_heading"],
        })
    pf_anchor = "\n}\n\nSTALLED_NORMAL_IMFD_JOB_IDS ="
    pf_line = f"\n    '{rec['contract_id']}': {json.dumps(pf_obj)},"
    preflight_src = _R2P.replace_exact(preflight_src, pf_anchor, pf_line + pf_anchor, "preflight append")

    # 3. Invoke-GuardedSsh.ps1
    inp_esc = rec["deck_filename"].replace(".", "\\.")
    uel_esc = rec["uel_filename"].replace(".", "\\.")
    pbs_esc = rec["pbs"].replace(".", "\\.")
    man_esc = Path(rec["manifest_rel"]).name.replace(".", "\\.")
    v = rec["ssh_guard_var"]
    if is_stage2:
        pat = f"^{rec['run_dir']}/(?:preflight_package49_authorization\\.py|g0_stage1_terminal_receipt\\.json|{inp_esc}|{uel_esc}|job_notifications\\.sh|n2_execution_guard\\.py|{pbs_esc}|{man_esc}|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$"
    else:
        pat = f"^{rec['run_dir']}/(?:preflight_package49_authorization\\.py|{inp_esc}|{uel_esc}|job_notifications\\.sh|n2_execution_guard\\.py|{pbs_esc}|{man_esc}|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$"
    var_anchor = "\n    if (-not $source.StartsWith($root,"
    var_line = f"\n    {v} = ($RemotePath -match '{pat}')"
    ssh_src = _R2P.replace_exact(ssh_src, var_anchor, var_line + var_anchor, "ssh var append")
    cond_anchor = ") -or\n        $RemotePath.Contains('..')"
    ssh_src = _R2P.replace_exact(ssh_src, cond_anchor, f" -or {v}) -or\n        $RemotePath.Contains('..')", "ssh cond append")

    return trust_src, preflight_src, ssh_src


def build_c2_c01_conforming_and_register_dc() -> Dict[str, Any]:
    donor_state, donor_meta = pilot.load_causal_1429595_inc190(
        pilot.C2_V4_SOLVE_DIR / "PK_C2_C00_EXP5R2_DONOR_V4.inp", pilot.EV_1429595_DIR
    )
    # Triggered at max_d=0.3045 (within 0.30-0.40 earlier trigger) -> OFFLINE ZZ PROXY
    marked, branch, extra = pilot.select_driver_marked_eids(donor_state, allowed_max_level=1, zz_top_frac=0.04)
    ref_out = cgr.refine_multilevel_red_green_from_base(
        donor_state.mesh.nodes,
        donor_state.mesh.quads,
        donor_state.mesh.tris,
        bottom_nids=donor_state.mesh.n_bottom,
        top_nids=donor_state.mesh.n_top,
        pin_nids=donor_state.mesh.n_pin,
        marked_eids_by_level=[marked],
    )
    tr_state, tr_mech = cgr.transfer_donor_state_to_conforming_mesh(donor_state, ref_out)
    meta = build_conforming_cycle_packages(
        pkg_dir_name="P1_case2_c01_exp5_r2_conf_u0055_entryq",
        deck_name="PK_C2_C01_EXP5R2_CONF_U0055.inp",
        job_base="PK_C2_C01_EXP5R2_CONF_U0055",
        campaign_id="CROSSBENCH_EXP_V5_R2_P1_CASE2_C01_CONF_U0055",
        run_dir_base="/scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_conf_u0055",
        dc_contract_id="PK_C2_C01_EXP5R2_CONF_U0055_EQ_DC_EXACT_BINDING_V1",
        solve_contract_id="PK_C2_C01_EXP5R2_CONF_U0055_EQ_EXACT_BINDING_V1",
        dc_trust_const="LANE_B_P1_CASE2_C01_CONF_U0055_R2_ENTRYQ_DC_CONTRACT_ID",
        solve_trust_const="LANE_B_P1_CASE2_C01_CONF_U0055_R2_ENTRYQ_SOLVE_CONTRACT_ID",
        dc_ssh_var="$isLaneBC2C01ConfU0055DcUpload",
        solve_ssh_var="$isLaneBC2C01ConfU0055SolveUpload",
        tr_state=tr_state,
        ref_meta=ref_out,
        tr_mech=tr_mech,
        donor_meta=donor_meta,
        u2_adv=0.007000,
        step2_dt=0.005,
        step2_print_freq=2,
        walltime_solve_h=2,
        hypothesis=(
            "Priority 1 C01 conforming Red-Green (Q4+T3, 0 hanging ties) receiver from causal 1429595 Inc-190 "
            f"(u2={donor_meta['u2_mm']:.6f} mm, max_d={donor_meta['donor_max_d']:.4f} in 0.30-0.40 trigger; "
            f"sizing={branch}): eliminates 1429653 *EQUATION x IENFORCE ACT_L=1 conflict, holds at u2=0.005501 mm "
            "then monotonic *STATIC Step-2 (dt=0.005, LINE SEARCH=4) to 0.007000 mm with FREQ=1 ODB / FREQ=2 DAT."
        ),
    )
    out_summary = {
        "schema": "C2_C01_CONFORMING_PACKAGE_SUMMARY_V1",
        "driver_branch": branch,
        "donor_max_d": donor_meta["donor_max_d"],
        "conformity": ref_out["conformity"],
        "hole_checks": ref_out["hole_checks"],
        "posm_lifted_gps": tr_mech["energy_and_consistency_accounting"]["num_gps_activated_by_posm"],
        "packages": meta,
    }
    _R2P.write_lf(PKG_BASE / "P1_case2_c01_exp5_r2_conf_u0055_entryq/PACKAGE_BUILD_SUMMARY.json", json.dumps(out_summary, indent=2) + "\n")
    return out_summary


def deploy_stage_live(rec: Dict[str, Any], *, is_stage2: bool = False, dc_rec: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    t0 = LIVE_TRUST.read_text(encoding="utf-8").replace("\r\n", "\n")
    p0 = LIVE_PREFLIGHT.read_text(encoding="utf-8").replace("\r\n", "\n")
    s0 = LIVE_GUARDED_SSH.read_text(encoding="utf-8").replace("\r\n", "\n")
    t1, p1, s1 = _register_stage_into_live_sources(t0, p0, s0, rec, is_stage2=is_stage2, dc_rec=dc_rec)
    _R2P.write_lf(LIVE_TRUST, t1)
    _R2P.write_lf(LIVE_PREFLIGHT, p1)
    _R2P.write_lf(LIVE_GUARDED_SSH, s1)
    py_compile.compile(str(LIVE_TRUST), doraise=True)
    py_compile.compile(str(LIVE_PREFLIGHT), doraise=True)
    subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         f"$e=$null;$t=$null;[void][System.Management.Automation.Language.Parser]::ParseFile('{LIVE_GUARDED_SSH}',[ref]$t,[ref]$e);if($e.Count -ne 0){{exit 1}}"],
        stdin=subprocess.DEVNULL, capture_output=True, check=True,
    )
    return {
        "exp_v5_g0_patch_trust_root.py": _sha256_upper(LIVE_TRUST),
        "preflight_package49_authorization.py": _sha256_upper(LIVE_PREFLIGHT),
        "Invoke-GuardedSsh.ps1": _sha256_upper(LIVE_GUARDED_SSH),
    }


def build_c2_c01_conforming_r2_nols_and_register_dc() -> Dict[str, Any]:
    donor_state, donor_meta = pilot.load_causal_1429595_inc190(
        pilot.C2_V4_SOLVE_DIR / "PK_C2_C00_EXP5R2_DONOR_V4.inp", pilot.EV_1429595_DIR
    )
    marked, branch, _ = pilot.select_driver_marked_eids(donor_state, allowed_max_level=1, zz_top_frac=0.04)
    ref_out = cgr.refine_multilevel_red_green_from_base(
        donor_state.mesh.nodes,
        donor_state.mesh.quads,
        donor_state.mesh.tris,
        bottom_nids=donor_state.mesh.n_bottom,
        top_nids=donor_state.mesh.n_top,
        pin_nids=donor_state.mesh.n_pin,
        marked_eids_by_level=[marked],
    )
    tr_state, tr_mech = cgr.transfer_donor_state_to_conforming_mesh(donor_state, ref_out)
    meta = build_conforming_cycle_packages(
        pkg_dir_name="P1_case2_c01_exp5_r2_conf_u0055_r2_entryq",
        deck_name="PK_C2_C01_EXP5R2_CONF_U0055_R2.inp",
        job_base="PK_C2_C01_EXP5R2_CONF_U0055_R2",
        campaign_id="CROSSBENCH_EXP_V5_R2_P1_CASE2_C01_CONF_U0055_R2",
        run_dir_base="/scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_conf_u0055_r2",
        dc_contract_id="PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ_DC_EXACT_BINDING_V1",
        solve_contract_id="PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ_EXACT_BINDING_V1",
        dc_trust_const="LANE_B_P1_CASE2_C01_CONF_U0055_R2_OPT_DC_CONTRACT_ID",
        solve_trust_const="LANE_B_P1_CASE2_C01_CONF_U0055_R2_OPT_SOLVE_CONTRACT_ID",
        dc_ssh_var="$isLaneBC2C01ConfU0055R2DcUpload",
        solve_ssh_var="$isLaneBC2C01ConfU0055R2SolveUpload",
        tr_state=tr_state,
        ref_meta=ref_out,
        tr_mech=tr_mech,
        donor_meta=donor_meta,
        u2_adv=0.005800,
        step2_dt=0.025,
        step2_print_freq=1,
        step2_line_search=False,
        step2_extrapolation="NO",
        walltime_solve_h=2,
        hypothesis=(
            "Priority 1 C01-R2 conforming Red-Green (0 hanging ties) receiver from causal 1429595 Inc-190 "
            f"(u2={donor_meta['u2_mm']:.6f} mm, max_d={donor_meta['donor_max_d']:.4f}): removes 1429757 Step-2 "
            "LINE SEARCH=4 clamping on NODE 326 and sets EXTRAPOLATION=NO in Step-2-Advance to u2=0.005800 mm (40 incs) for C02 handoff."
        ),
    )
    out_summary = {
        "schema": "C2_C01_CONFORMING_PACKAGE_SUMMARY_V1",
        "driver_branch": branch,
        "donor_max_d": donor_meta["donor_max_d"],
        "conformity": ref_out["conformity"],
        "hole_checks": ref_out["hole_checks"],
        "posm_lifted_gps": tr_mech["energy_and_consistency_accounting"]["num_gps_activated_by_posm"],
        "packages": meta,
    }
    _R2P.write_lf(PKG_BASE / "P1_case2_c01_exp5_r2_conf_u0055_r2_entryq/PACKAGE_BUILD_SUMMARY.json", json.dumps(out_summary, indent=2) + "\n")
    return out_summary


if __name__ == "__main__":
    s = build_c2_c01_conforming_r2_nols_and_register_dc()
    print("BUILT_C2_C01_CONF_R2:", json.dumps({
        "conformity": s["conformity"],
        "holes": s["hole_checks"],
        "dc_man": s["packages"]["dc"]["manifest_rel"],
        "solve_man": s["packages"]["solve"]["manifest_rel"],
    }, indent=2))
