#!/usr/bin/env python3
"""Build the CASE2_PATHAHEAD_RERUN_V1 refined-notch Case 2 donor DC+SOLVE package.

- Mesh: C00 Case 2 V4 base (2,906 el) refined by conforming red-green Q4+T3 inside the
  symmetric notch disc r<=4*l0=0.030 mm around (0.50,0.50) until h_mean <= 0.0030 mm
  (h_target=(l0/2)/1.25; hard gate threshold l0/2=0.00375 mm). No future crack corridor.
- Deck: 3-layer EXP_V5_R2 (f42_mixed_uel_committed_obstacle_exp_v5_r2.for 3DCE168B...)
  virgin donor, E=210 GPa nu=0.30 Gc=0.0027 l0=0.0075 k=1e-7, C2 cosine-blended ramp
  0 -> 0.006950 mm at t=0.90, hold 0.90..1.0, dt=0.002 (500 incs), Step-1
  TIME INCREMENTATION 60,60,70,80,75,4,100,10, LINE SEARCH=4, N_PHYS U1/U2/U3 + SDV
  FREQ=1. Causal donor prefix (max_d~0.30) is selected post-solve from DAT/ODB.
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

import build_c2_c01_conforming_package as bc1  # noqa: E402
import case2_pathahead_common as c2  # noqa: E402
import offline_cosine_ramp_g6 as cosr  # noqa: E402
import shared_deck_and_pkg_builder_v2 as sdb  # noqa: E402

TEMPLATE_DC_DIR = PKG_BASE / "P1_case2_c00_exp5_r2_donor_v4_entryq/dc"
TEMPLATE_SV_DIR = PKG_BASE / "P1_case2_c00_exp5_r2_donor_v4_entryq/solve"
TEMPLATE_DC_MAN = "M1_PK_C2_C00_EXP5R2_DONOR_V4_EQ_DC_MANIFEST.json"
TEMPLATE_SV_MAN = "M1_PK_C2_C00_EXP5R2_DONOR_V4_EQ_MANIFEST.json"

PKG_NAME = "P1_case2_pa_d0_exp5_r2_h05_cos_entryq"
DST = PKG_BASE / PKG_NAME
JOB_BASE = "PK_C2_PA_D0_H05_COS"
DECK = f"{JOB_BASE}.inp"
DC_JOB = f"{JOB_BASE}_EQ_DC"
SV_JOB = f"{JOB_BASE}_EQ"
DC_MAN = f"M1_{DC_JOB}_MANIFEST.json"
SV_MAN = f"M1_{SV_JOB}_MANIFEST.json"
DC_PBS = f"submit_{DC_JOB}.pbs"
SV_PBS = f"submit_{SV_JOB}.pbs"
RUN_DC = "/scratchtemp/pr21vyci/runs/mode1_c2_pa_d0_h05_cos_entryq_dc"
RUN_SV = "/scratchtemp/pr21vyci/runs/mode1_c2_pa_d0_h05_cos_entryq_solve"
CAMPAIGN = "CB_R2_P1_C2_PA_D0_H05_COS"
DC_CONTRACT = f"{JOB_BASE}_ENTRYQ_DC_EXACT_BINDING_V1"
SV_CONTRACT = f"{JOB_BASE}_ENTRYQ_EXACT_BINDING_V1"
DC_TRUST = "LANE_B_P1_C2_PA_D0_H05_COS_DC_CONTRACT_ID"
SV_TRUST = "LANE_B_P1_C2_PA_D0_H05_COS_SOLVE_CONTRACT_ID"
DC_SSH = "$isLaneBP1C2PaD0H05CosDcUpload"
SV_SSH = "$isLaneBP1C2PaD0H05CosSolveUpload"
HEADING = "EXP_V5_R2 Method C PK_C2_PA_D0_H05_COS"

U2_HOLD_MM = 0.006950
U2_KNEE_MM = 0.005000
T_KNEE = 0.20
T_HOLD = 0.90
DT_AMP = 0.005
DT_STEP = 0.002
AMP_NAME = "RAMP_HOLD_C2_PA_COSINE"
STEP1_CONTROLS = "60, 60, 70, 80, 75, 4, 100, 10"


def _sha_low(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().lower()


def _sha_up(p: Path) -> str:
    return _sha_low(p).upper()


def _write_lf(p: Path, txt: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(txt.replace("\r\n", "\n").encode("utf-8"))


def _amplitude_block() -> Tuple[str, Dict[str, Any]]:
    u_fn, meta = cosr.make_c2_cosine_schedule(
        T_KNEE, U2_KNEE_MM, T_HOLD, U2_HOLD_MM, w_knee=0.10, w_hold=0.14,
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
    meta["u2_knee_mm"] = U2_KNEE_MM
    return "\n".join(lines) + "\n", meta


def _build_deck(ref: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    tmp = DST / "dc" / "_base_builder.inp"
    base_info = sdb.write_3layer_exp_v5_deck(
        tmp,
        ref["nodes"], ref["quads"], ref["tris"],
        bottom_nids=sorted(ref["bottom_nids"]),
        top_nids=sorted(ref["top_nids"]),
        pin_nid=min(ref["pin_nids"]),
        rp_coords=(0.5, 1.0),
        l0_mm=c2.L0_MM, gc_kn_mm=c2.GC_KN_MM, e_gpa=c2.E_GPA, nu=c2.NU, k_res=c2.K_RES,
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
        "** Abaqus Input Deck - EXP_V5_R2 (C1 Regime B, 3DCE168B) Method C Case 2 Path-Ahead Donor\n"
        f"** Job Label: {JOB_BASE}\n"
        f"** Physical Mesh: {len(ref['nodes'])} nodes, {len(ref['quads'])+len(ref['tris'])} elements "
        f"({len(ref['quads'])} quads, {len(ref['tris'])} tris)\n"
        f"** Material: E={c2.E_GPA:.1f} GPa, nu={c2.NU:.2f}, Gc={c2.GC_KN_MM:.6f} kN/mm, l0={c2.L0_MM:.4f} mm, k={c2.K_RES:.1e}\n"
        f"** Loading: C2 cosine ramp 0 -> {U2_HOLD_MM:.6f} mm at t=0.90, hold 0.90..1.0\n"
        "** ==========================================================\n"
    )
    marker = "** ==========================================================\n"
    start = base_txt.find(marker)
    hdr_end = base_txt.find(marker, start + len(marker))
    if start != 0 or hdr_end < 0:
        raise RuntimeError("Unexpected generated deck header layout")
    hdr_end += len(marker)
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
        STEP1_CONTROLS,
        "*CONTROLS, PARAMETERS=LINE SEARCH",
        "4",
        "*BOUNDARY",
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
    for needle in ("N_BOTTOM, 2, 2, 0.0", "N_TOP, 1, 1, 0.0", "N_PIN, 1, 1, 0.0",
                   f"{c2.L0_MM:.4f}, {c2.GC_KN_MM:.6f}, {c2.E_GPA:.1f}, {c2.NU:.2f}"):
        if needle not in full:
            raise RuntimeError(f"Deck missing required content: {needle}")
    return full, {"base_info": base_info, "amp_meta": amp_meta}


def build_package() -> Dict[str, Any]:
    import path_ahead_gate as pag
    base_mesh = c2.parse_case2_mesh(c2.C00_DONOR_INP)
    geo0 = pag.element_geometry(base_mesh["nodes"], base_mesh["quads"], base_mesh["tris"])
    band0 = sorted(g["h_mean"] for g in geo0.values() if ((g["cx"] - 0.5) ** 2 + (g["cy"] - 0.5) ** 2) ** 0.5 <= 4.0 * c2.L0_MM)
    ref = c2.build_refined_donor_mesh(base_mesh)
    if not ref["conformity"]["conforming_q4_t3"] or ref["conformity"]["hanging_ties"] != 0:
        raise RuntimeError(f"Refined donor mesh failed conformity: {ref['conformity']}")
    if not all(h["hole_interior_untouched"] for h in ref["hole_checks"]):
        raise RuntimeError("Refined donor mesh violated hole interior")
    geo1 = pag.element_geometry(ref["nodes"], ref["quads"], ref["tris"])
    band1 = sorted(g["h_mean"] for g in geo1.values() if ((g["cx"] - 0.5) ** 2 + (g["cy"] - 0.5) ** 2) ** 0.5 <= 4.0 * c2.L0_MM)
    if band1[-1] > 0.5 * c2.L0_MM + 1e-12:
        raise RuntimeError(f"Refined donor band h_max {band1[-1]} exceeds l0/2={0.5*c2.L0_MM}")

    nodes, quads, tris = ref["nodes"], ref["quads"], ref["tris"]
    nphys = len(quads) + len(tris)
    nn = len(nodes)
    deck_txt, deck_meta = _build_deck(ref)

    dc_dir, sv_dir = DST / "dc", DST / "solve"
    for d in (dc_dir, sv_dir):
        d.mkdir(parents=True, exist_ok=True)
        _write_lf(d / DECK, deck_txt)
    deck_low = _sha_low(dc_dir / DECK)
    deck_up = deck_low.upper()

    for fn in ("f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "job_notifications.sh", "n2_execution_guard.py"):
        for d in (dc_dir, sv_dir):
            (d / fn).write_bytes((TEMPLATE_DC_DIR / fn).read_bytes())
    if _sha_up(dc_dir / "f42_mixed_uel_committed_obstacle_exp_v5_r2.for") != bc1.EXP_V5_R2_UEL_SHA:
        raise RuntimeError("R2 UEL SHA mismatch")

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
            "attempt_id": "pk_c2_pa_d0_h05_cos_eq_dc-0001",
            "auth_id": f"{DC_JOB}-AUTH-0001",
            "reservation_id": f"RES-{DC_JOB}-0001",
            "attempt_prefix": "pk_c2_pa_d0_h05_cos_eq_dc_",
            "walltime_hours": 1, "stage_kind": "HOLD_DATACHECK",
            "ssh_guard_var": DC_SSH, "template": template_dc,
        },
        "solve": {
            "dir": sv_dir, "is_dc": False,
            "trust_const": SV_TRUST, "contract_id": SV_CONTRACT,
            "manifest_name": SV_MAN, "batch_name": f"M1_{SV_JOB}",
            "operation_id": f"{CAMPAIGN}_SOLVE", "job_id": SV_JOB,
            "pbs": SV_PBS, "run_dir": RUN_SV,
            "attempt_id": "pk_c2_pa_d0_h05_cos_eq-0001",
            "auth_id": f"{SV_JOB}-AUTH-0001",
            "reservation_id": f"RES-{SV_JOB}-0001",
            "attempt_prefix": "pk_c2_pa_d0_h05_cos_eq_",
            "walltime_hours": 4, "stage_kind": "DONOR_SOLVE",
            "ssh_guard_var": SV_SSH, "template": template_sv,
        },
    }

    hypothesis = (
        "CASE2_PATHAHEAD_RERUN_V1 refined-notch Case 2 donor (approved HND-...-035 Q1): C00 2906-el mesh refined by "
        "conforming red-green in symmetric notch disc r<=4*l0=0.030 mm to h<=0.0030 mm (l0/2 gate 0.00375); EXP_V5_R2 "
        "UEL 3DCE168B; C2 cosine ramp 0->0.00695 mm at t=0.90 then hold; Step-1 controls 60,60,70,80,75,4,100,10, "
        "LINE SEARCH=4; causal prefix max_d~0.30 selected post-solve."
    )
    hold_design = {
        "u2_hold_mm": U2_HOLD_MM, "u2_knee_mm": U2_KNEE_MM, "t_knee": T_KNEE,
        "t_hold_start": T_HOLD, "dt_step": DT_STEP, "dt_amp": DT_AMP,
        "amplitude_name": AMP_NAME, "amplitude_type": "C2_cosine_blended",
        "step1_only": True, "step1_time_controls": STEP1_CONTROLS, "line_search": 4,
        "l0_mm": c2.L0_MM, "gc_kn_mm": c2.GC_KN_MM, "e_gpa": c2.E_GPA, "nu": c2.NU,
        "h_target_mm": 0.0030, "h_gate_mm": 0.00375, "lookahead_mm": 0.030,
        "reference_cutoff_note": "causal prefix max_d~0.30 selected post-solve (above old 1429595 u2=0.005501).",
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
            "powershell -NoProfile -ExecutionPolicy Bypass -File .\\scripts\\hpc\\Invoke-Mode1Execution.ps1 "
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
            "n_bottom": len(ref["bottom_nids"]), "n_top": len(ref["top_nids"]),
            "pin_node": min(ref["pin_nids"]), "rp_node": 999999,
            "n_hanging_equations": 0, "conforming_red_green": True,
            "green_q4_split_count": 0, "green_t3_split_count": len(tris),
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
        man["queue_reroute_note"] = "CASE2_PATHAHEAD_RERUN_V1 refined donor entryq route; identical physics/UEL/tolerances."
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
        "schema": "C2_PA_V1_DONOR_PACKAGE_SUMMARY",
        "package": PKG_NAME,
        "generated_by_model": "DeepSeek V4.1 Flash (coordinator, sole writer)",
        "mesh_source": str(c2.C00_DONOR_INP.relative_to(ROOT).as_posix()),
        "mesh_source_sha256": c2.sha256_upper(c2.C00_DONOR_INP),
        "nphys": nphys, "nnode": nn, "n_quads": len(quads), "n_tris": len(tris),
        "l0_mm": c2.L0_MM, "gc_kn_mm": c2.GC_KN_MM, "e_gpa": c2.E_GPA, "nu": c2.NU, "k_res": c2.K_RES,
        "uel_sha256": bc1.EXP_V5_R2_UEL_SHA,
        "frozen_uel_sha256": c2.FROZEN_UEL_SHA,
        "refinement_design": {
            "type": "conforming_red_green_Q4_T3",
            "band_center_mm": [0.5, 0.5], "band_radius_mm": round(4.0 * c2.L0_MM, 7),
            "uses_future_crack_corridor": False,
            "h_target_mm": ref["h_target_mm"], "h_gate_mm": round(0.5 * c2.L0_MM, 7),
            "h_target_ratio_of_l0": 0.40,
            "base_band_elems": len(band0), "base_band_h_max_mm": round(band0[-1], 7),
            "base_band_h_max_over_l0": round(band0[-1] / c2.L0_MM, 5),
            "final_band_elems": len(band1),
            "final_band_h_min_mm": ref["band_h_min_mm"],
            "final_band_h_median_mm": ref["band_h_median_mm"],
            "final_band_h_max_mm": ref["band_h_max_mm"],
            "final_band_h_max_over_l0": ref["band_h_max_over_l0"],
            "passes": ref["passes"],
        },
        "mesh_comparison": {
            "base_c00_v4": {"elems": len(base_mesh["quads"]) + len(base_mesh["tris"]), "nodes": len(base_mesh["nodes"])},
            "refined_donor": {
                "elems": nphys, "q4": len(quads), "t3": len(tris), "nodes": nn,
                "conformity": ref["conformity"], "hole_checks": ref["hole_checks"],
                "ahead_r3l0_elems": ref["ahead_r3l0_elems"],
                "ahead_r3l0_h_median_mm": ref["ahead_r3l0_h_median_mm"],
                "ahead_r3l0_h_max_mm": ref["ahead_r3l0_h_max_mm"],
                "ahead_r3l0_max_h_over_l0": ref["ahead_r3l0_max_h_over_l0"],
                "tip_to_nearest_coarse_edge_mm": ref["tip_to_nearest_coarse_edge_mm"],
                "hard_gate_boundary_2l0_mm": round(2.0 * c2.L0_MM, 7),
            },
        },
        "early_trigger_and_criteria": {
            "donor_cutoff": "first causal frame with nodal max_d >= 0.30 (target ~0.30, pre-existing 0.50 gate replaced)",
            "path_ahead_gate": {
                "lookahead_l0": 4.0, "boundary_l0": 2.0, "h_gate_over_l0": 0.5,
                "h_target_over_l0": 0.4, "bc_collar_rings": 10,
                "d_front": 0.20, "d_max_intact": 0.45, "d_tip": 0.50,
                "hole_annulus_extension": True, "uses_future_frames": False,
            },
            "severance_definition": "terminal RF2 <= 5% of observed peak",
            "reference_peaks_kN": {
                "normal_partial_1429992": 0.54471624,
                "normal_1430228": "pending/running (verify on completion)",
                "method_a_1430215": 0.60830435,
            },
        },
        "amplitude_meta": deck_meta["amp_meta"],
        "hold_design": hold_design,
        "deck_sha256": deck_up, "mesh_sha256": mesh_sha,
        "d_lb_digest": d_lb_digest, "conn_digest": conn_digest,
        "packages": {k: {kk: vv for kk, vv in v.items() if kk != "template"} for k, v in recs.items()},
    }
    _write_lf(DST / "PACKAGE_BUILD_SUMMARY.json", json.dumps(summary, indent=2) + "\n")
    _write_lf(DST / "PACKAGE_RECORDS.json", json.dumps(recs, indent=2) + "\n")
    print("BUILT C2 PA DONOR:", json.dumps({
        "deck_sha256": deck_up, "mesh_sha256": mesh_sha,
        "dc_manifest": recs["dc"]["manifest_sha256"],
        "solve_manifest": recs["solve"]["manifest_sha256"],
        "nphys": nphys, "nnode": nn,
    }))
    return recs


def main() -> int:
    recs = build_package()
    if "--deploy-dc" in sys.argv[1:]:
        h = bc1.deploy_stage_live(recs["dc"], is_stage2=False)
        print("DEPLOYED C2 PA DONOR DC:", json.dumps(h))
    if "--deploy-solve" in sys.argv[1:]:
        h = bc1.deploy_stage_live(recs["solve"], is_stage2=True, dc_rec=recs["dc"])
        print("DEPLOYED C2 PA DONOR SOLVE:", json.dumps(h))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
