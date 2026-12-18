#!/usr/bin/env python3
"""Build the Case 3 (Pandey-Kumar Sec 4.3 Rectangular Notched Plate with Hole and Pins)
R2-UEL cosine-ramp early-trigger donor DC+SOLVE package.

- Geometry/mesh: existing 4671-element Case 3 coarse Q4+T3 mesh (4812 nodes, 3 circular
  holes: two r=5 pin holes at (20,100)/(20,20), central r=10 hole at (36.5,51), 0.4-mm
  thick notch x=0..10 at y=70). No old checkpoint/state is reused.
- Physics: l0=0.285 mm, Gc=0.00228 kN/mm, E=210 GPa, nu=0.30, k=1e-7; frozen R2 UEL
  f42_mixed_uel_committed_obstacle_exp_v5_r2.for (3DCE168B...).
- Loading: C2 cosine-blended ramp 0 -> u2_hold=0.0480 mm at t=0.90, hold 0.90..1.0,
  dt=0.001 (1000 increments), LINE SEARCH=4. Early-trigger causal prefix (max_d
  0.30-0.40) is selected post-solve from output frames.
- BCs: lower pin hole fully fixed (N_BOTTOM U1+U2=0), upper pin hole U1=0 and DOF2 tied
  to RP 999999 via *EQUATION, RP DOF2 pulled by amplitude.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

THIS_DIR = Path(__file__).resolve().parent
ROOT = THIS_DIR.parents[2]
V2 = ROOT / "results/validation/cross_benchmark_resolution_v2"
PKG_BASE = ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
for _p in (str(ROOT), str(THIS_DIR), str(V2)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import audit_p0_c1_donor_v4_six_gates as sixg  # noqa: E402
import isolated_hole_snapback_and_mitigation as hsm  # noqa: E402
import offline_cosine_ramp_g6 as cosr  # noqa: E402
import shared_deck_and_pkg_builder_v2 as sdb  # noqa: E402
import build_c2_c01_conforming_package as bc1  # noqa: E402

SRC_DECK = ROOT / "models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_COARSE_JOB1.inp"
TEMPLATE_DC_DIR = PKG_BASE / "P2_case4_exp5_r2_seven_hole_v6_cosine_entryq/dc"
TEMPLATE_SV_DIR = PKG_BASE / "P2_case4_exp5_r2_seven_hole_v6_cosine_entryq/solve"
TEMPLATE_DC_MAN = "M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ_DC_MANIFEST.json"
TEMPLATE_SV_MAN = "M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ_MANIFEST.json"

PKG_NAME = "P3_case3_c00_exp5_r2_donor_v1_entryq"
DST = PKG_BASE / PKG_NAME
JOB_BASE = "PK_C3_C00_EXP5R2_DONOR_V1"
DECK = f"{JOB_BASE}.inp"
DC_JOB = f"{JOB_BASE}_EQ_DC"
SV_JOB = f"{JOB_BASE}_EQ"
DC_MAN = f"M1_{DC_JOB}_MANIFEST.json"
SV_MAN = f"M1_{SV_JOB}_MANIFEST.json"
DC_PBS = f"submit_{DC_JOB}.pbs"
SV_PBS = f"submit_{SV_JOB}.pbs"
RUN_DC = "/scratchtemp/pr21vyci/runs/mode1_c3_c00_exp5r2_donor_v1_entryq_dc"
RUN_SV = "/scratchtemp/pr21vyci/runs/mode1_c3_c00_exp5r2_donor_v1_entryq_solve"
CAMPAIGN = "CROSSBENCH_EXP_V5_R2_P3_CASE3_HOLD_EQ_V1"
DC_CONTRACT = "PK_C3_C00_EXP5R2_DONOR_V1_ENTRYQ_DC_EXACT_BINDING_V1"
SV_CONTRACT = "PK_C3_C00_EXP5R2_DONOR_V1_ENTRYQ_EXACT_BINDING_V1"
DC_TRUST = "LANE_B_P3_CASE3_DONOR_V1_DC_CONTRACT_ID"
SV_TRUST = "LANE_B_P3_CASE3_DONOR_V1_SOLVE_CONTRACT_ID"
DC_SSH = "$isLaneBP3C3DonorV1DcUpload"
SV_SSH = "$isLaneBP3C3DonorV1SolveUpload"
HEADING = "EXP_V5_R2 Method C PK_C3_C00_EXP5R2_DONOR_V1"

U2_HOLD_MM = 0.0480
T_KNEE = 0.20
T_HOLD = 0.90
DT_AMP = 0.005
DT_STEP = 0.001
AMP_NAME = "RAMP_HOLD_C3_V1_COSINE"
C3_L0 = 0.2850
C3_GC = 0.00228
C3_E = 210.0
C3_NU = 0.30
C3_KRES = 1.0e-7


def _sha_low(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().lower()


def _sha_up(p: Path) -> str:
    return _sha_low(p).upper()


def _write_lf(p: Path, txt: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(txt.replace("\r\n", "\n").encode("utf-8"))


def _load_c3_mesh() -> Dict[str, Any]:
    m = sixg.parse_case1_inp_mesh(SRC_DECK)
    lower = set(m.get("n_lower_hole") or [])
    upper = set(m.get("n_upper_hole") or [])
    if len(lower) != 16 or len(upper) != 16:
        raise RuntimeError(f"Case 3 pin-hole nsets unexpected: lower={len(lower)} upper={len(upper)}")
    nodes, quads, tris = m["nodes"], m["quads"], m["tris"]
    if sorted(nodes) != list(range(1, len(nodes) + 1)):
        raise RuntimeError("Case 3 physical node IDs are not contiguous")
    eids = sorted(list(quads) + list(tris))
    if eids != list(range(1, len(eids) + 1)):
        raise RuntimeError("Case 3 physical element IDs are not contiguous")
    circles = hsm.detect_circular_hole_boundaries(
        nodes, quads, tris, plate_bounds=(0.0, 65.0, 0.0, 120.0), slit_y=70.0, slit_a0=10.0,
    )
    if len(circles) != 3:
        raise RuntimeError(f"Expected 3 Case 3 circular holes, detected {len(circles)}")
    return {
        "nodes": nodes, "quads": quads, "tris": tris, "n_lower": lower, "n_upper": upper,
        "circles": circles,
    }


def _amplitude_block() -> Tuple[str, Dict[str, Any]]:
    u2_knee = U2_HOLD_MM * 0.7874015748031497
    u_fn, meta = cosr.make_c2_cosine_schedule(
        T_KNEE, u2_knee, T_HOLD, U2_HOLD_MM, w_knee=0.10, w_hold=0.14,
    )
    pts: List[Tuple[float, float]] = []
    n_pts = int(round(T_HOLD / DT_AMP))
    for i in range(n_pts + 1):
        t = min(T_HOLD, round(i * DT_AMP, 8))
        pts.append((t, min(1.0, max(0.0, u_fn(t) / U2_HOLD_MM))))
    pts[-1] = (T_HOLD, 1.0)
    pts.append((1.0, 1.0))
    lines = [f"*AMPLITUDE, NAME={AMP_NAME}, DEFINITION=TABULAR"]
    for i in range(0, len(pts), 4):
        chunk = pts[i:i + 4]
        lines.append(", ".join(f"{t:.6f}, {a:.12f}" for t, a in chunk))
    meta = dict(meta)
    meta["amplitude_points"] = len(pts)
    meta["u2_hold_mm"] = U2_HOLD_MM
    return "\n".join(lines) + "\n", meta


def _build_deck(mesh: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    tmp = DST / "dc" / "_base_builder.inp"
    base_info = sdb.write_3layer_exp_v5_deck(
        tmp,
        mesh["nodes"], mesh["quads"], mesh["tris"],
        bottom_nids=sorted(mesh["n_lower"]),
        top_nids=sorted(mesh["n_upper"]),
        pin_nid=min(mesh["n_lower"]),
        rp_coords=(20.0, 100.0),
        l0_mm=C3_L0, gc_kn_mm=C3_GC, e_gpa=C3_E, nu=C3_NU, k_res=C3_KRES,
        fix_top_u1=True,
        hanging_ties=[],
        d_by_nid=None, gp_h_by_elem=None,
        step_mode="DONOR_STATIC",
        u2_step1=U2_HOLD_MM, u2_step2=U2_HOLD_MM,
        job_label=JOB_BASE,
        include_nodal_phase_output=True,
        output_freq_step2=1,
    )
    base_txt = tmp.read_text(encoding="utf-8").replace("\r\n", "\n")
    tmp.unlink()
    head = (
        "** ==========================================================\n"
        "** Abaqus Input Deck - EXP_V5_R2 (C1 Regime B, 3DCE168B) Method C Case 3 Donor\n"
        f"** Job Label: {JOB_BASE}\n"
        f"** Physical Mesh: {len(mesh['nodes'])} nodes, {len(mesh['quads'])+len(mesh['tris'])} elements "
        f"({len(mesh['quads'])} quads, {len(mesh['tris'])} tris)\n"
        f"** Material: E={C3_E:.1f} GPa, nu={C3_NU:.2f}, Gc={C3_GC:.6f} kN/mm, l0={C3_L0:.4f} mm, k={C3_KRES:.1e}\n"
        "** Loading: C2 cosine ramp 0 -> 0.048000 mm at t=0.90, hold 0.90..1.0\n"
        "** ==========================================================\n"
    )
    marker = "** ==========================================================\n"
    start = base_txt.find(marker)
    end_marker = "** ==========================================================\n"
    # Replace the initial header block (up to second marker occurrence after Job Label).
    hdr_end = base_txt.find(end_marker, start + len(marker))
    if start != 0 or hdr_end < 0:
        raise RuntimeError("Unexpected generated deck header layout")
    hdr_end += len(end_marker)
    txt = head + base_txt[hdr_end:]
    txt = txt.replace("EXP_V5 Method C " + JOB_BASE, "EXP_V5_R2 Method C " + JOB_BASE, 1)

    amp_block, amp_meta = _amplitude_block()
    step_idx = txt.find("*STEP, NAME=Step-1")
    if step_idx < 0:
        raise RuntimeError("Base deck missing Step-1")
    body = txt[:step_idx]
    tail = "\n".join([
        amp_block.rstrip("\n"),
        "*STEP, NAME=Step-1, NLGEOM=NO, INC=4000",
        "*STATIC",
        f"{DT_STEP}, 1.0, 1.0e-11, {DT_STEP}",
        "*CONTROLS, PARAMETERS=TIME INCREMENTATION",
        "20, 20, 25, 35, 30, 4, 50, 10",
        "*CONTROLS, PARAMETERS=LINE SEARCH",
        "4",
        "*BOUNDARY",
        "N_BOTTOM, 1, 1, 0.0",
        "N_BOTTOM, 2, 2, 0.0",
        "N_PIN, 1, 1, 0.0",
        "N_TOP, 1, 1, 0.0",
        "N_RP, 1, 1, 0.0",
        f"*BOUNDARY, AMPLITUDE={AMP_NAME}",
        f"N_RP, 2, 2, {U2_HOLD_MM:.6f}",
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
        "",
    ])
    full = body + tail
    for needle in ("N_BOTTOM, 1, 1, 0.0", "N_BOTTOM, 2, 2, 0.0", "N_TOP, 1, 1, 0.0",
                   f"{C3_L0:.4f}, {C3_GC:.6f}, {C3_E:.1f}, {C3_NU:.2f}"):
        if needle not in full:
            raise RuntimeError(f"Deck missing required content: {needle}")
    return full, {"base_info": base_info, "amp_meta": amp_meta}


def build_package() -> Dict[str, Any]:
    mesh = _load_c3_mesh()
    nodes, quads, tris = mesh["nodes"], mesh["quads"], mesh["tris"]
    nphys = len(quads) + len(tris)
    nn = len(nodes)
    deck_txt, deck_meta = _build_deck(mesh)

    dc_dir, sv_dir = DST / "dc", DST / "solve"
    for d in (dc_dir, sv_dir):
        d.mkdir(parents=True, exist_ok=True)
    for d in (dc_dir, sv_dir):
        _write_lf(d / DECK, deck_txt)
    deck_low = _sha_low(dc_dir / DECK)
    deck_up = deck_low.upper()

    # Shared frozen files copied from the verified V6 cosine donor package.
    for fn in ("f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "job_notifications.sh", "n2_execution_guard.py"):
        for d in (dc_dir, sv_dir):
            (d / fn).write_bytes((TEMPLATE_DC_DIR / fn).read_bytes())
    if _sha_up(dc_dir / "f42_mixed_uel_committed_obstacle_exp_v5_r2.for") != bc1.EXP_V5_R2_UEL_SHA:
        raise RuntimeError("R2 UEL SHA mismatch")

    # Obstacle/connectivity digest from same writer logic as build_c2_c01.
    a6mod = sdb._load_a6_module()
    bounds = [(nid, 0.0, 1.0) for nid in range(1, nn + 1)]
    elems = []
    for eid in range(1, nphys + 1):
        if eid in quads:
            elems.append((eid, 1, 4, [int(x) for x in quads[eid]]))
        else:
            elems.append((eid, 3, 3, [int(x) for x in tris[eid]]))
    ih2, ih3 = a6mod.obst_digests(nn, bounds, elems)
    conn_bytes = "\n".join(f"{eid} {jt} {nl} " + " ".join(str(c) for c in conn) for eid, jt, nl, conn in elems).encode("ascii")
    mesh_sha = hashlib.sha256(conn_bytes).hexdigest().upper()
    d_lb_digest = a6mod.hex16(ih2)
    conn_digest = a6mod.hex16(ih3)
    ob_lines = [
        "A6OBSTACLE v1",
        f"uel_anchor={bc1.EXP_V5_R2_ANCHOR_SHA}",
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

    template_dc = json.loads((TEMPLATE_DC_DIR / TEMPLATE_DC_MAN).read_text(encoding="utf-8"))
    template_sv = json.loads((TEMPLATE_SV_DIR / TEMPLATE_SV_MAN).read_text(encoding="utf-8"))

    stages = {
        "dc": {
            "dir": dc_dir, "is_dc": True,
            "trust_const": DC_TRUST, "contract_id": DC_CONTRACT,
            "manifest_name": DC_MAN, "batch_name": f"M1_{DC_JOB}",
            "operation_id": f"{CAMPAIGN}_DC", "job_id": DC_JOB,
            "pbs": DC_PBS, "run_dir": RUN_DC,
            "attempt_id": "pk_c3_c00_exp5r2_donor_v1_eq_dc-0001",
            "auth_id": f"{DC_JOB}-AUTH-0001",
            "reservation_id": f"RES-{DC_JOB}-0001",
            "attempt_prefix": "pk_c3_c00_exp5r2_donor_v1_eq_dc_",
            "walltime_hours": 1, "stage_kind": "HOLD_DATACHECK",
            "ssh_guard_var": DC_SSH, "template": template_dc,
        },
        "solve": {
            "dir": sv_dir, "is_dc": False,
            "trust_const": SV_TRUST, "contract_id": SV_CONTRACT,
            "manifest_name": SV_MAN, "batch_name": f"M1_{SV_JOB}",
            "operation_id": f"{CAMPAIGN}_SOLVE", "job_id": SV_JOB,
            "pbs": SV_PBS, "run_dir": RUN_SV,
            "attempt_id": "pk_c3_c00_exp5r2_donor_v1_eq-0001",
            "auth_id": f"{SV_JOB}-AUTH-0001",
            "reservation_id": f"RES-{SV_JOB}-0001",
            "attempt_prefix": "pk_c3_c00_exp5r2_donor_v1_eq_",
            "walltime_hours": 4, "stage_kind": "DONOR_SOLVE",
            "ssh_guard_var": SV_SSH, "template": template_sv,
        },
    }

    hypothesis = (
        "Case 3 Pandey-Kumar Sec 4.3 rectangular notched plate with hole and pins: R2 UEL "
        "(3DCE168B) coarse 4671-el donor with C2 cosine ramp 0->0.0480 mm at t=0.90 and hold to t=1.0; "
        "l0=0.285 mm, Gc=0.00228 kN/mm; early-trigger causal prefix max_d 0.30-0.40 selected post-solve."
    )
    hold_design = {
        "u2_hold_mm": U2_HOLD_MM,
        "u2_knee_mm": U2_HOLD_MM * 0.7874015748031497,
        "t_knee": T_KNEE,
        "t_hold_start": T_HOLD,
        "dt_step": DT_STEP,
        "dt_amp": DT_AMP,
        "amplitude_name": AMP_NAME,
        "step1_only": True,
        "l0_mm": C3_L0,
        "gc_kn_mm": C3_GC,
        "e_gpa": C3_E,
        "nu": C3_NU,
        "reference_benchmark_peak_kn": 4.231911,
        "reference_peak_u2_mm": 0.05625312402844429,
        "reference_cutoff_note": "u2=0.048 lies below qualified peak (~0.0561 mm) and targets max_d~0.35-0.40.",
    }

    recs: Dict[str, Any] = {}
    dc_man_path = dc_dir / DC_MAN
    for kind in ("dc", "solve"):
        sub = stages[kind]
        is_dc = sub["is_dc"]
        st_dir = sub["dir"]
        files_map = {
            DECK: deck_low,
            "f42_mixed_uel_committed_obstacle_exp_v5_r2.for": bc1.EXP_V5_R2_UEL_SHA.lower(),
            "job_notifications.sh": _sha_low(st_dir / "job_notifications.sh"),
            "n2_execution_guard.py": _sha_low(st_dir / "n2_execution_guard.py"),
        }
        # build contract files
        spec = {
            "mode": "FRESH", "stage": 1 if is_dc else 2,
            "job_kind": "DATACHECK" if is_dc else "SOLVE",
            "job_id": sub["job_id"], "operation_id": sub["operation_id"],
            "contract_id": sub["contract_id"], "attempt_id": sub["attempt_id"],
            "auth_id": sub["auth_id"], "reservation_id": sub["reservation_id"],
            "attempt_prefix": sub["attempt_prefix"], "run_dir": sub["run_dir"],
            "pbs": sub["pbs"], "walltime_hours": sub["walltime_hours"],
            "deck_filename": DECK, "deck_sha256": deck_low,
            "nphys": nphys, "nnode": nn, "mesh_sha256": mesh_sha,
        }
        obst_low, obst_sig_low = bc1._R2P.write_contract_pair(st_dir, "cb_obstacle_v1", ob_txt)
        auth_txt = bc1._R2P.build_r2_auth_txt(spec, CAMPAIGN, bc1.EXP_V5_R2_UEL_SHA, bc1.EXP_V5_R2_ANCHOR_SHA)
        auth_low, auth_sig = bc1._R2P.write_contract_pair(st_dir, "cb_attempt_auth_v1", auth_txt)
        exec_txt = bc1._R2P.build_r2_exec_mode_txt(spec, CAMPAIGN, auth_low.upper(), bc1.EXP_V5_R2_UEL_SHA, bc1.EXP_V5_R2_ANCHOR_SHA)
        exec_low, exec_sig = bc1._R2P.write_contract_pair(st_dir, "cb_exec_mode_v3", exec_txt)
        pbs_txt = bc1._R2P.build_r2_pbs(spec, "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", bc1.EXP_V5_R2_UEL_SHA)
        _write_lf(st_dir / sub["pbs"], pbs_txt)
        pbs_low = _sha_low(st_dir / sub["pbs"])
        files_map.update({
            sub["pbs"]: pbs_low,
            "cb_exec_mode_v3.txt": exec_low, "cb_exec_mode_v3.sha256": exec_sig,
            "cb_attempt_auth_v1.txt": auth_low, "cb_attempt_auth_v1.sha256": auth_sig,
            "cb_obstacle_v1.txt": obst_low, "cb_obstacle_v1.sha256": obst_sig_low,
        })
        cmd = (
            'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 '
            f'-RemoteCommand "qsub -q entryq {sub["run_dir"]}/{sub["pbs"]}"'
        )
        cmd_sha = hashlib.sha256(cmd.encode("utf-8")).hexdigest().lower()
        man = json.loads(json.dumps(sub["template"]))
        man["campaign_id"] = CAMPAIGN
        man["batch_name"] = sub["batch_name"]
        man["operation_id"] = sub["operation_id"]
        man["g0_qualification_contract"] = sub["contract_id"]
        man["stage"] = 1 if is_dc else 2
        man["stage_kind"] = sub["stage_kind"]
        man["stage_job_name"] = sub["job_id"]
        man["remote_run_dir"] = sub["run_dir"]
        man_rel_win = (st_dir / sub["manifest_name"]).relative_to(ROOT).as_posix().replace("/", "\\")
        man["controller_entrypoint"] = (
            f"powershell -NoProfile -ExecutionPolicy Bypass -File .\\scripts\\hpc\\Invoke-Mode1Execution.ps1 "
            f"-ManifestPath {man_rel_win}"
        )
        man["purpose"] = hypothesis
        man["remediation_note"] = hypothesis
        man["launched_deck_sha256"] = deck_up
        man["canonical_mesh_sha256"] = mesh_sha
        man["nphys"] = nphys
        man["nnode"] = nn
        man["attempt_id"] = sub["attempt_id"]
        man["auth_id"] = sub["auth_id"]
        man["reservation_id"] = sub["reservation_id"]
        man["uel_sha256"] = bc1.EXP_V5_R2_UEL_SHA
        man["uel_content_anchor_sha256"] = bc1.EXP_V5_R2_ANCHOR_SHA
        man["deck_stats"] = {
            "n_nodes": nn, "n_quads": len(quads), "n_tris": len(tris), "n_phys": nphys,
            "n_bottom": len(mesh["n_lower"]), "n_top": len(mesh["n_upper"]),
            "pin_node": min(mesh["n_lower"]), "rp_node": 999999,
            "n_hanging_equations": 0, "conforming_red_green": True,
            "green_q4_split_count": 0, "green_t3_split_count": 0,
            "inp_sha256": deck_low, "restart_read": False,
        }
        man["contract_summary"] = {
            "mode": "FRESH", "nnode": nn, "nphys": nphys, "mesh_sha256": mesh_sha,
            "d_lb_digest": d_lb_digest, "conn_digest": conn_digest,
            "d_lb_max": 0.0, "d_lb_min": 0.0,
            "contract_files": {
                k: files_map[k] for k in (
                    "cb_exec_mode_v3.txt", "cb_exec_mode_v3.sha256",
                    "cb_attempt_auth_v1.txt", "cb_attempt_auth_v1.sha256",
                    "cb_obstacle_v1.txt", "cb_obstacle_v1.sha256",
                )
            },
        }
        man["files"] = files_map
        man["jobs"] = [{
            "id": sub["job_id"],
            "job_kind": "DATACHECK" if is_dc else "SOLVE",
            "execution_mode": "DATACHECK" if is_dc else "SOLVE",
            "datacheck": f"{DC_JOB}.dat",
            "input": DECK,
            "user_subroutine": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "pbs": sub["pbs"], "command": cmd, "command_sha256": cmd_sha,
            "cpus": 1, "memory_gb": 16, "walltime_hours": sub["walltime_hours"],
            "queue": "entryq", "execution": "single-rank serial",
            "mpi": False, "smp": False, "depends_on": [], "max_submissions": 1,
            "purpose": hypothesis,
        }]
        if not is_dc:
            man["predecessor_dc_job_id"] = DC_JOB
            man["predecessor_dc_manifest_sha256"] = _sha_low(dc_man_path)
        man["queue_reroute_note"] = "Case 3 donor entryq route; identical deck/UEL/tolerances."
        man["hold_equilibration_design"] = hold_design
        _write_lf(st_dir / sub["manifest_name"], json.dumps(man, indent=2) + "\n")
        recs[kind] = {
            **sub,
            "campaign_id": CAMPAIGN,
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": bc1.EXP_V5_R2_UEL_SHA,
            "uel_anchor_sha256": bc1.EXP_V5_R2_ANCHOR_SHA,
            "deck_filename": DECK,
            "deck_sha256_upper": deck_up,
            "deck_heading": HEADING,
            "manifest_rel": str((st_dir / sub["manifest_name"]).relative_to(ROOT).as_posix()),
            "manifest_sha256": _sha_up(st_dir / sub["manifest_name"]),
            "pbs_sha256": pbs_low.upper(),
            "command": cmd,
            "cb_exec_mode_sha256": exec_low.upper(),
            "cb_attempt_auth_sha256": auth_low.upper(),
            "obst_txt_sha256": obst_low.upper(),
            "mesh_sha256": mesh_sha, "d_lb_digest": d_lb_digest, "conn_digest": conn_digest,
            "nphys": nphys, "nnode": nn,
            "technical_stage": "C1-2",
        }
        recs[kind].pop("template", None)
        recs[kind].pop("dir", None)
        recs[kind].pop("is_dc", None)

    summary = {
        "schema": "C3_C00_R2_COSINE_DONOR_PACKAGE_V1",
        "package": PKG_NAME,
        "mesh_source": str(SRC_DECK.relative_to(ROOT).as_posix()),
        "nphys": nphys, "nnode": nn,
        "n_lower_hole": sorted(mesh["n_lower"]),
        "n_upper_hole": sorted(mesh["n_upper"]),
        "circles": [{"cx": c["cx"], "cy": c["cy"], "r": c["r"], "n_boundary_nodes": c["n_boundary_nodes"]} for c in mesh["circles"]],
        "l0_mm": C3_L0, "gc_kn_mm": C3_GC, "e_gpa": C3_E, "nu": C3_NU,
        "u2_hold_mm": U2_HOLD_MM,
        "deck_sha256": deck_up,
        "mesh_sha256": mesh_sha,
        "d_lb_digest": d_lb_digest, "conn_digest": conn_digest,
        "amplitude_meta": deck_meta["amp_meta"],
        "base_deck_stats": deck_meta["base_info"],
        "hold_design": hold_design,
    }
    _write_lf(DST / "PACKAGE_BUILD_SUMMARY.json", json.dumps(summary, indent=2) + "\n")
    _write_lf(DST / "PACKAGE_RECORDS.json", json.dumps(recs, indent=2) + "\n")
    print("BUILT C3 DONOR:", json.dumps({
        "deck_sha256": deck_up, "mesh_sha256": mesh_sha,
        "dc_manifest": recs["dc"]["manifest_sha256"],
        "solve_manifest": recs["solve"]["manifest_sha256"],
        "nphys": nphys, "nnode": nn, "u2_hold_mm": U2_HOLD_MM,
    }))
    return recs


def main() -> int:
    recs = build_package()
    if "--deploy-dc" in sys.argv[1:]:
        h = bc1.deploy_stage_live(recs["dc"], is_stage2=False)
        print("DEPLOYED C3 DONOR DC:", json.dumps(h))
    if "--deploy-solve" in sys.argv[1:]:
        h = bc1.deploy_stage_live(recs["solve"], is_stage2=True, dc_rec=recs["dc"])
        print("DEPLOYED C3 DONOR SOLVE:", json.dumps(h))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
