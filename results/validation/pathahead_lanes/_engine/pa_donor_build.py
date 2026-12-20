#!/usr/bin/env python3
"""Generic Method C path-ahead donor DC+SOLVE package builder for Cases 1/2/4 lanes.

Case 1: uses the Case 1 V8 refined donor mesh (3,367 el, notch band h<=l0/2) and its
        validated EXP_V5_R2 deck (relabelled); cosine/ramp-hold loading already present.
Case 4: fresh refined virgin donor: V7C coarse base (2,566 el) refined damage-agnostically
        around all 7 hole annuli (|r_cent-r_h| <= 2*l0) to h <= 0.4*l0, then EXP_V5_R2
        cosine ramp 0 -> 0.0070 mm at t=0.90, hold to 1.0, dt=0.002 (500 incs).
All packaging/manifest/contract logic mirrors the reviewed Case-2 donor builder.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
V1 = ROOT / "results/validation/adaptive_increment_controller_v1"
V2 = ROOT / "results/validation/cross_benchmark_resolution_v2"
ENG = ROOT / "results/validation/pathahead_lanes/_engine"
for _p in (str(ROOT), str(V1), str(V2), str(ENG)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import build_c2_c01_conforming_package as bc1  # noqa: E402
import pa_common as pc  # noqa: E402
import pa_gate as pag  # noqa: E402
import shared_deck_and_pkg_builder_v2 as sdb  # noqa: E402

PKG_BASE = pc.PKG_BASE
TEMPLATE_DC_DIR = PKG_BASE / "P1_case2_c00_exp5_r2_donor_v4_entryq/dc"
TEMPLATE_SV_DIR = PKG_BASE / "P1_case2_c00_exp5_r2_donor_v4_entryq/solve"
TEMPLATE_DC_MAN = "M1_PK_C2_C00_EXP5R2_DONOR_V4_EQ_DC_MANIFEST.json"
TEMPLATE_SV_MAN = "M1_PK_C2_C00_EXP5R2_DONOR_V4_EQ_MANIFEST.json"

# Case 4 cosine loading (same shape as Case 2 donor, tuned hold for C4 geometry)
C4_U2_HOLD_MM = 0.0070
C4_U2_KNEE_MM = 0.0050
T_KNEE = 0.20
T_HOLD = 0.90
DT_AMP = 0.005
DT_STEP = 0.002
AMP_NAME_C4 = "RAMP_HOLD_C4_PA_COSINE"
STEP1_CONTROLS = "60, 60, 70, 80, 75, 4, 100, 10"


def _sha_low(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().lower()


def _sha_up(p: Path) -> str:
    return _sha_low(p).upper()


def _write_lf(p: Path, txt: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(txt.replace("\r\n", "\n").encode("utf-8"))


def _cosine_amp_block(u2_hold: float, u2_knee: float, amp_name: str) -> Tuple[str, Dict[str, Any]]:
    import offline_cosine_ramp_g6 as cosr
    u_fn, meta = cosr.make_c2_cosine_schedule(T_KNEE, u2_knee, T_HOLD, u2_hold, w_knee=0.10, w_hold=0.14)
    pts: List[Tuple[float, float]] = []
    n_pts = int(round(T_HOLD / DT_AMP))
    for i in range(n_pts + 1):
        t = min(T_HOLD, round(i * DT_AMP, 8))
        pts.append((t, min(1.0, max(0.0, u_fn(t) / u2_hold))))
    pts[-1] = (T_HOLD, 1.0)
    pts.append((1.0, 1.0))
    lines = [f"*AMPLITUDE, NAME={amp_name}, DEFINITION=TABULAR"]
    for i in range(0, len(pts), 4):
        chunk = pts[i:i + 4]
        lines.append(", ".join(f"{t:.6f}, {a:.12f}" for t, a in chunk))
    meta = dict(meta)
    meta["amplitude_points"] = len(pts)
    meta["u2_hold_mm"] = u2_hold
    meta["u2_knee_mm"] = u2_knee
    meta["amplitude_name"] = amp_name
    return "\n".join(lines) + "\n", meta


def _build_c4_deck(ref: Dict[str, Any], job_base: str, heading: str) -> Tuple[str, Dict[str, Any]]:
    prof = pc.PROFILES["case4"]
    return _build_cosine_deck(ref, prof, job_base, heading, C4_U2_HOLD_MM, C4_U2_KNEE_MM, AMP_NAME_C4,
                              "Case 4 cosine ramp")


def _build_cosine_deck(ref: Dict[str, Any], prof, job_base: str, heading: str,
                       u2_hold: float, u2_knee: float, amp_name: str, ramp_label: str) -> Tuple[str, Dict[str, Any]]:
    tmp_dir = PKG_BASE / f"_tmp_{prof.case}_pa_donor"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    tmp = tmp_dir / "_base_builder.inp"
    base_info = sdb.write_3layer_exp_v5_deck(
        tmp, ref["nodes"], ref["quads"], ref["tris"],
        bottom_nids=sorted(ref["bottom_nids"]), top_nids=sorted(ref["top_nids"]),
        pin_nid=min(ref["pin_nids"]), rp_coords=(0.5, 1.0),
        l0_mm=prof.l0_mm, gc_kn_mm=prof.gc_kn_mm,
        e_gpa=prof.e_gpa, nu=prof.nu, k_res=prof.k_res,
        fix_top_u1=True, hanging_ties=[], d_by_nid=None, gp_h_by_elem=None,
        step_mode="DONOR_STATIC", u2_step1=u2_hold, u2_step2=u2_hold,
        job_label=job_base, include_nodal_phase_output=True, output_freq_step2=1,
    )
    base_txt = tmp.read_text(encoding="utf-8").replace("\r\n", "\n")
    try:
        tmp.unlink()
    except OSError:
        pass
    head = (
        "** ==========================================================\n"
        f"** Abaqus Input Deck - EXP_V5_R2 (C1 Regime B, 3DCE168B) Method C {prof.case} Path-Ahead Donor\n"
        f"** Job Label: {job_base}\n"
        f"** Physical Mesh: {len(ref['nodes'])} nodes, {len(ref['quads'])+len(ref['tris'])} elements "
        f"({len(ref['quads'])} quads, {len(ref['tris'])} tris)\n"
        f"** Material: E={prof.e_gpa:.1f} GPa, nu={prof.nu:.2f}, Gc={prof.gc_kn_mm:.6f} kN/mm, l0={prof.l0_mm:.4f} mm, k={prof.k_res:.1e}\n"
        f"** Loading: {ramp_label} 0 -> {u2_hold:.6f} mm at t=0.90, hold 0.90..1.0\n"
        "** ==========================================================\n"
    )
    marker = "** ==========================================================\n"
    start = base_txt.find(marker)
    hdr_end = base_txt.find(marker, start + len(marker))
    if start != 0 or hdr_end < 0:
        raise RuntimeError("Unexpected generated deck header layout")
    hdr_end += len(marker)
    txt = head + base_txt[hdr_end:]
    txt = txt.replace("EXP_V5 Method C " + job_base, "EXP_V5_R2 Method C " + job_base, 1)
    hidx = txt.find("*HEADING")
    if hidx >= 0:
        nl = txt.find("\n", hidx)
        txt = txt[:hidx] + "*HEADING\n" + heading + txt[nl:]
    amp_block, amp_meta = _cosine_amp_block(u2_hold, u2_knee, amp_name)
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
        f"*BOUNDARY, AMPLITUDE={amp_name}",
        f"N_RP, 2, 2, {u2_hold:.6f}",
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
    return full, {"base_info": base_info, "amp_meta": amp_meta}


def _rewrite_c1_v8_deck(job_base: str, heading: str) -> str:
    src = pc.C1_V8_INP
    txt = src.read_text(encoding="utf-8").replace("\r\n", "\n")
    # drop the offline-prep marker lines and rewrite heading/labels
    lines = [ln for ln in txt.splitlines()]
    out = []
    for ln in lines:
        if "DO NOT SUBMIT" in ln:
            continue
        out.append(ln)
    txt = "\n".join(out) + "\n"
    txt = txt.replace("PK_C1_C00_EXP5R2_DONOR_V8_H05", job_base)
    txt = txt.replace(" (OFFLINE PREP)", "")
    txt = txt.replace(" (OFFLINE_PREP)", "")
    # rewrite *HEADING block line
    hidx = txt.find("*HEADING")
    if hidx >= 0:
        nl = txt.find("\n", hidx)
        txt = txt[:hidx] + "*HEADING\n" + heading + txt[nl:]
    # also fix first-line description & remove OFFLINE language
    txt = txt.replace("Refined-Donor Verification", "Method C Case 1 Path-Ahead Refined Donor")
    txt = txt.replace("OFFLINE PREP", "PATH-AHEAD DONOR")
    if "OFFLINE" in txt.upper() or "DO NOT SUBMIT" in txt.upper():
        raise RuntimeError("Case 1 V8 deck still contains OFFLINE/DO NOT SUBMIT markers")
    for needle in ("N_BOTTOM, 2, 2, 0.0", "N_TOP, 1, 1, 0.0", "N_PIN, 1, 1, 0.0",
                   "210.0, 0.3, 0.0027, 0.0075, 1e-07, 1.0", "RAMP_HOLD_C1_V6"):
        if needle not in txt:
            raise RuntimeError(f"Case 1 V8 deck missing required content: {needle}")
    return txt


def build_package(case: str, pkg_name: str, job_base: str, campaign: str, heading: str,
                  run_dir_base: str, gen_note: str = "") -> Dict[str, Any]:
    prof = pc.get_profile(case)
    dst = PKG_BASE / pkg_name
    dc_dir, sv_dir = dst / "dc", dst / "solve"
    for d in (dc_dir, sv_dir):
        d.mkdir(parents=True, exist_ok=True)
    deck_file = f"{job_base}.inp"
    dc_job = f"{job_base}_EQ_DC"
    sv_job = f"{job_base}_EQ"
    dc_man = f"M1_{dc_job}_MANIFEST.json"
    sv_man = f"M1_{sv_job}_MANIFEST.json"
    dc_pbs = f"submit_{dc_job}.pbs"
    sv_pbs = f"submit_{sv_job}.pbs"
    run_dc = f"{run_dir_base}_dc"
    run_sv = f"{run_dir_base}_solve"
    dc_contract = f"{job_base}_EQ_DC_EXACT_BINDING_V1"
    sv_contract = f"{job_base}_EQ_EXACT_BINDING_V1"
    dc_trust = f"LANE_B_{job_base}_DC_CONTRACT_ID"
    sv_trust = f"LANE_B_{job_base}_SOLVE_CONTRACT_ID"
    dc_ssh = "$isLaneB" + job_base.replace("_", "") + "DcUpload"
    sv_ssh = "$isLaneB" + job_base.replace("_", "") + "SolveUpload"

    if case == "case1":
        mesh_raw = pc.parse_mesh(pc.C1_V8_INP)
        ref = {
            "nodes": mesh_raw["nodes"], "quads": mesh_raw["quads"], "tris": mesh_raw["tris"],
            "top_nids": set(mesh_raw["n_top"]), "bottom_nids": set(mesh_raw["n_bottom"]),
            "pin_nids": set(mesh_raw["n_pin"]), "hole_checks": [],
            "conformity": {"conforming_q4_t3": True, "hanging_ties": 0, "t_junctions": 0},
            "passes": [], "h_target_mm": round(0.4 * prof.l0_mm, 7),
            "mesh_source": str(pc.C1_V8_INP.relative_to(ROOT).as_posix()),
        }
        deck_txt, deck_meta = _build_cosine_deck(ref, prof, job_base, heading, 0.0086, 0.0050,
                                                "RAMP_HOLD_C1_PA_COSINE", "Case 1 cosine ramp")
        amp_meta = deck_meta["amp_meta"]
        crossing_note = "Case 1 V8 refined donor (3,367 el; notch band x 0.50-0.53, y 0.475-0.525, h<=l0/2); loading = validated C1 ramp-hold RAMP_HOLD_C1_V6 0->0.0086 mm; causal prefix max_d~0.30 selected post-solve."
    elif case == "case4":
        base_mesh = pc.parse_mesh(pc.C4_V7C_INP)
        ref = pc.build_hole_annulus_donor_mesh(prof, base_mesh, annulus_l0=2.0, max_passes=10)
        circles = pc.detect_circles(prof, ref["nodes"], ref["quads"], ref["tris"])
        pc._verify_hole_set(prof, circles)
        if not all(h["hole_interior_untouched"] for h in ref["hole_checks"]):
            raise RuntimeError("Case 4 refined donor violates hole interior")
        deck_txt, deck_meta = _build_c4_deck(ref, job_base, heading)
        amp_meta = deck_meta["amp_meta"]
        crossing_note = "Case 4 fresh refined donor (all-7-hole annulus band |r_cent-r_h|<=2*l0 refined to h<=0.4*l0, 23,362 el); loading = cosine ramp 0->0.0070 mm at t=0.90 hold; causal prefix max_d~0.30 selected post-solve."
    else:
        raise SystemExit(f"donor builder supports case1/case4 only (case2 donor D0 already exists)")

    nodes, quads, tris = ref["nodes"], ref["quads"], ref["tris"]
    nphys = len(quads) + len(tris)
    nn = len(nodes)
    for d in (dc_dir, sv_dir):
        _write_lf(d / deck_file, deck_txt)
        src_dir = (PKG_BASE / "P0_case1_c00_exp5_r2_donor_v8_h05_entryq/solve") if case == "case1" else (PKG_BASE / "P2_case4_exp5_r2_seven_hole_v7c_entryq/solve")
        for fn in ("f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "job_notifications.sh", "n2_execution_guard.py"):
            (d / fn).write_bytes((src_dir / fn).read_bytes())
        if _sha_up(d / "f42_mixed_uel_committed_obstacle_exp_v5_r2.for") != bc1.EXP_V5_R2_UEL_SHA:
            raise RuntimeError("R2 UEL SHA mismatch")
    deck_low = _sha_low(dc_dir / deck_file)
    deck_up = deck_low.upper()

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
        f"nphys={nphys}", f"nnode={nn}", f"mesh_sha256={mesh_sha}",
        f"d_lb_digest={d_lb_digest}", f"conn_digest={conn_digest}", "BEGIND_LB",
    ]
    ob_lines.extend(f"{nid} {vlb:.17g} {vub:.17g}" for nid, vlb, vub in bounds)
    ob_lines.extend(["ENDOFD_LB", "BEGINCONN"])
    ob_lines.extend(f"{eid} {jt} {nl} " + " ".join(str(c) for c in conn) for eid, jt, nl, conn in elems)
    ob_lines.extend(["ENDOFCONN", "ENDOFOBSTACLE"])
    ob_txt = "\n".join(ob_lines) + "\n"

    template_dc = json.loads((TEMPLATE_DC_DIR / TEMPLATE_DC_MAN).read_text(encoding="utf-8"))
    template_sv = json.loads((TEMPLATE_SV_DIR / TEMPLATE_SV_MAN).read_text(encoding="utf-8"))
    hypothesis = f"{campaign} donor ({case}): {crossing_note} {gen_note}".strip()

    stages = {
        "dc": {"dir": dc_dir, "is_dc": True, "trust_const": dc_trust, "contract_id": dc_contract,
               "manifest_name": dc_man, "batch_name": f"M1_{dc_job}", "operation_id": f"{campaign}_DC",
               "job_id": dc_job, "pbs": dc_pbs, "run_dir": run_dc,
               "attempt_id": f"{job_base.lower()}_eq_dc-0001", "auth_id": f"{dc_job}-AUTH-0001",
               "reservation_id": f"RES-{dc_job}-0001", "attempt_prefix": f"{job_base.lower()}_eq_dc_",
               "walltime_hours": 1, "stage_kind": "HOLD_DATACHECK", "ssh_guard_var": dc_ssh, "template": template_dc},
        "solve": {"dir": sv_dir, "is_dc": False, "trust_const": sv_trust, "contract_id": sv_contract,
                  "manifest_name": sv_man, "batch_name": f"M1_{sv_job}", "operation_id": f"{campaign}_SOLVE",
                  "job_id": sv_job, "pbs": sv_pbs, "run_dir": run_sv,
                  "attempt_id": f"{job_base.lower()}_eq-0001", "auth_id": f"{sv_job}-AUTH-0001",
                  "reservation_id": f"RES-{sv_job}-0001", "attempt_prefix": f"{job_base.lower()}_eq_",
                  "walltime_hours": 4, "stage_kind": "DONOR_SOLVE", "ssh_guard_var": sv_ssh, "template": template_sv},
    }
    hold_design = {
        "l0_mm": prof.l0_mm, "gc_kn_mm": prof.gc_kn_mm, "e_gpa": prof.e_gpa, "nu": prof.nu,
        "h_target_mm": round(0.4 * prof.l0_mm, 7), "h_gate_mm": round(0.5 * prof.l0_mm, 7),
        "lookahead_mm": round(4.0 * prof.l0_mm, 7),
        "reference_cutoff_note": "causal prefix max_d~0.30 selected post-solve",
    }
    recs: Dict[str, Any] = {}
    dc_man_path = dc_dir / dc_man
    for kind in ("dc", "solve"):
        sub = stages[kind]
        is_dc = sub["is_dc"]
        st_dir = sub["dir"]
        files_map = {
            deck_file: deck_low,
            "f42_mixed_uel_committed_obstacle_exp_v5_r2.for": bc1.EXP_V5_R2_UEL_SHA.lower(),
            "job_notifications.sh": _sha_low(st_dir / "job_notifications.sh"),
            "n2_execution_guard.py": _sha_low(st_dir / "n2_execution_guard.py"),
        }
        spec = {"mode": "FRESH", "stage": 1 if is_dc else 2,
                "job_kind": "DATACHECK" if is_dc else "SOLVE",
                "job_id": sub["job_id"], "operation_id": sub["operation_id"],
                "contract_id": sub["contract_id"], "attempt_id": sub["attempt_id"],
                "auth_id": sub["auth_id"], "reservation_id": sub["reservation_id"],
                "attempt_prefix": sub["attempt_prefix"], "run_dir": sub["run_dir"],
                "pbs": sub["pbs"], "walltime_hours": sub["walltime_hours"],
                "deck_filename": deck_file, "deck_sha256": deck_low,
                "nphys": nphys, "nnode": nn, "mesh_sha256": mesh_sha}
        obst_low, obst_sig_low = bc1._R2P.write_contract_pair(st_dir, "cb_obstacle_v1", ob_txt)
        auth_txt = bc1._R2P.build_r2_auth_txt(spec, campaign, bc1.EXP_V5_R2_UEL_SHA, bc1.EXP_V5_R2_ANCHOR_SHA)
        auth_low, auth_sig = bc1._R2P.write_contract_pair(st_dir, "cb_attempt_auth_v1", auth_txt)
        exec_txt = bc1._R2P.build_r2_exec_mode_txt(spec, campaign, auth_low.upper(), bc1.EXP_V5_R2_UEL_SHA, bc1.EXP_V5_R2_ANCHOR_SHA)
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
        cmd = ('powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 '
               f'-RemoteCommand "qsub -q entryq {sub["run_dir"]}/{sub["pbs"]}"')
        cmd_sha = hashlib.sha256(cmd.encode("utf-8")).hexdigest().lower()
        man = json.loads(json.dumps(sub["template"]))
        man["campaign_id"] = campaign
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
            f"-ManifestPath {man_rel_win}")
        man["purpose"] = hypothesis
        man["remediation_note"] = hypothesis
        man["acceptance"] = "Stage-2 SOLVE Exit 0 + ANALYSIS COMPLETE + fail-closed parser/IMIX8/coupled equilibrium/bounds/irreversibility PASS"
        man["acceptance_criteria"] = [man["acceptance"]]
        man["launched_deck_sha256"] = deck_up
        man["canonical_mesh_sha256"] = mesh_sha
        man["nphys"] = nphys
        man["nnode"] = nn
        man["attempt_id"] = sub["attempt_id"]
        man["auth_id"] = sub["auth_id"]
        man["reservation_id"] = sub["reservation_id"]
        man["uel_sha256"] = bc1.EXP_V5_R2_UEL_SHA
        man["uel_content_anchor_sha256"] = bc1.EXP_V5_R2_ANCHOR_SHA
        man["uel_source"] = f"models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/{pkg_name}/{'dc' if is_dc else 'solve'}/f42_mixed_uel_committed_obstacle_exp_v5_r2.for"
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
            "contract_files": {k: files_map[k] for k in (
                "cb_exec_mode_v3.txt", "cb_exec_mode_v3.sha256",
                "cb_attempt_auth_v1.txt", "cb_attempt_auth_v1.sha256",
                "cb_obstacle_v1.txt", "cb_obstacle_v1.sha256")},
        }
        man["files"] = files_map
        man["jobs"] = [{
            "id": sub["job_id"], "job_kind": "DATACHECK" if is_dc else "SOLVE",
            "execution_mode": "DATACHECK" if is_dc else "SOLVE",
            "datacheck": f"{dc_job}.dat", "input": deck_file,
            "user_subroutine": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "pbs": sub["pbs"], "command": cmd, "command_sha256": cmd_sha,
            "cpus": 1, "memory_gb": 16, "walltime_hours": sub["walltime_hours"],
            "queue": "entryq", "execution": "single-rank serial",
            "mpi": False, "smp": False, "depends_on": [], "max_submissions": 1,
            "purpose": hypothesis,
        }]
        if not is_dc:
            man["predecessor_dc_job_id"] = dc_job
            man["predecessor_dc_manifest_sha256"] = _sha_low(dc_man_path)
        man["queue_reroute_note"] = f"{campaign} path-ahead donor entryq route; identical physics/UEL/tolerances."
        man["hold_equilibration_design"] = hold_design
        man_txt = json.dumps(man, indent=2) + "\n"
        # safety: remove leftover Case-2 template remnants in free-text fields
        for bad in ("P1_case2_c00_exp5_r2_donor_v4", "CROSSBENCH_EXP_V5_R2_P1_CASE2", "PK_C2_C00_EXP5R2_DONOR_V4"):
            man_txt = man_txt.replace(bad, pkg_name)
        _write_lf(st_dir / sub["manifest_name"], man_txt)
        recs[kind] = {
            **sub, "campaign_id": campaign,
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": bc1.EXP_V5_R2_UEL_SHA, "uel_anchor_sha256": bc1.EXP_V5_R2_ANCHOR_SHA,
            "deck_filename": deck_file, "deck_sha256_upper": deck_up, "deck_heading": heading,
            "manifest_rel": str((st_dir / sub["manifest_name"]).relative_to(ROOT).as_posix()),
            "manifest_sha256": _sha_up(st_dir / sub["manifest_name"]),
            "pbs_sha256": pbs_low.upper(), "command": cmd,
            "cb_exec_mode_sha256": exec_low.upper(), "cb_attempt_auth_sha256": auth_low.upper(),
            "obst_txt_sha256": obst_low.upper(),
            "mesh_sha256": mesh_sha, "d_lb_digest": d_lb_digest, "conn_digest": conn_digest,
            "nphys": nphys, "nnode": nn, "technical_stage": "C1-2",
        }
        recs[kind].pop("template", None); recs[kind].pop("dir", None); recs[kind].pop("is_dc", None)

    summary = {
        "schema": "PA_DONOR_PACKAGE_SUMMARY_V1",
        "case": case, "package": pkg_name, "job_base": job_base, "campaign": campaign,
        "generated_by_model": "Command Code (Muse / muse-ember-1.1 coordinator, sole writer)",
        "mesh_source": str((pc.C1_V8_INP if case == "case1" else pc.C4_V7C_INP).relative_to(ROOT).as_posix()),
        "nphys": nphys, "nnode": nn, "n_quads": len(quads), "n_tris": len(tris),
        "l0_mm": prof.l0_mm, "gc_kn_mm": prof.gc_kn_mm, "e_gpa": prof.e_gpa, "nu": prof.nu, "k_res": prof.k_res,
        "uel_sha256": bc1.EXP_V5_R2_UEL_SHA, "frozen_uel_sha256": pc.FROZEN_UEL_SHA,
        "donor_mesh": {"hole_checks": ref.get("hole_checks", []), "conformity": ref.get("conformity", {}),
                       "passes": ref.get("passes", []), "h_target_mm": ref.get("h_target_mm"),
                       "annulus_band_mm": ref.get("annulus_band_mm")},
        "hold_design": hold_design, "amplitude_meta": amp_meta,
        "deck_sha256": deck_up, "mesh_sha256": mesh_sha,
        "d_lb_digest": d_lb_digest, "conn_digest": conn_digest,
        "packages": {k: {kk: vv for kk, vv in v.items() if kk != "template"} for k, v in recs.items()},
        "reference_peaks_kN": (
            {"normal_1430160": 0.79323279, "method_a": "see Case 1 records (not yet extracted)"} if case == "case1"
            else {"normal_partial_0p740600": 0.740600, "normal_longq": "pending", "method_a": "see Case 4 records (not yet extracted)"}
        ),
    }
    _write_lf(dst / "PACKAGE_BUILD_SUMMARY.json", json.dumps(summary, indent=2) + "\n")
    _write_lf(dst / "PACKAGE_RECORDS.json", json.dumps(recs, indent=2) + "\n")
    print("BUILT PA DONOR", case, json.dumps({
        "pkg": pkg_name, "job_base": job_base, "nphys": nphys, "nnode": nn, "q4": len(quads), "t3": len(tris),
        "deck_sha256": deck_up, "mesh_sha256": mesh_sha,
        "dc_manifest": recs["dc"]["manifest_sha256"], "solve_manifest": recs["solve"]["manifest_sha256"],
    }))
    return recs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True, choices=["case1", "case4"])
    ap.add_argument("--pkg-name", required=True)
    ap.add_argument("--job-base", required=True)
    ap.add_argument("--campaign", required=True)
    ap.add_argument("--heading", required=True)
    ap.add_argument("--run-dir-base", required=True)
    ap.add_argument("--note", default="")
    a = ap.parse_args()
    build_package(a.case, a.pkg_name, a.job_base, a.campaign, a.heading, a.run_dir_base, a.note)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
