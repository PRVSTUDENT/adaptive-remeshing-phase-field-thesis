#!/usr/bin/env python3
"""Build independent EXP_V5_R1 (40D3803C) packages for Case 2 and canonical 7-hole Case 4 (Workstream 3).

100% independent of Case 1 donor job 1429337.mmaster02. Preserves historical P1_case2_c00_exp5_donor
and PK_F1726_SEVEN_HOLE_COARSE.inp completely unchanged. Zero PBS submissions.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import shutil
import sys
from typing import Any, Dict, List, Set, Tuple

import numpy as np

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
V2_DIR = REPO_ROOT / "results" / "validation" / "cross_benchmark_resolution_v2"
V1_DIR = REPO_ROOT / "results" / "validation" / "cross_benchmark_regression_v1"

for _p in (str(THIS_DIR), str(V2_DIR), str(V1_DIR), str(REPO_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import donor_space_refiner_v2 as refiner  # noqa: E402
import native_abaqus_driver as nad  # noqa: E402
import shared_benchmark_adapters as sba  # noqa: E402
import shared_deck_and_pkg_builder_v2 as bld  # noqa: E402


def _audit_mesh_signed_jacobians_and_topology(
    nodes: Dict[int, Tuple[float, float]],
    quads: Dict[int, List[int]],
    tris: Dict[int, List[int]],
    *,
    slit_y: float | None,
    slit_a0: float | None,
    hanging_ties: List[Any] | None = None,
) -> Dict[str, Any]:
    """Verify signed Q4 GP Jacobians > 0, signed T3 areas > 0, aspect ratios, slit isolation, and exact void loops (R3-CRITICAL-06)."""
    g0 = 1.0 / math.sqrt(3.0)
    gps = [(-g0, -g0), (g0, -g0), (g0, g0), (-g0, g0)]
    min_det_j = float("inf")
    neg_det_j_count = 0
    min_signed_area = float("inf")
    total_signed_area = 0.0
    max_aspect = 0.0
    slit_crossings = 0

    # Directed edge counts to extract exact geometric boundary loops (outer + holes/slit)
    edge_count: Dict[Tuple[int, int], int] = {}
    dir_edges: List[Tuple[int, int]] = []

    def _edge_len(a: int, b: int) -> float:
        ax, ay = nodes[a]
        bx, by = nodes[b]
        return math.hypot(bx - ax, by - ay)

    def _check_slit(conn: List[int]) -> bool:
        if slit_y is None or slit_a0 is None:
            return False
        xs = [nodes[n][0] for n in conn]
        ys = [nodes[n][1] for n in conn]
        if max(xs) < slit_a0 - 1e-6 and min(ys) < slit_y - 1e-7 and max(ys) > slit_y + 1e-7:
            return True
        return False

    for eid, conn in sorted(quads.items()):
        xy = np.array([nodes[n] for n in conn], dtype=float)
        # Signed polygon area via shoelace (CCW positive)
        s_area = 0.5 * sum(xy[i, 0] * xy[(i + 1) % 4, 1] - xy[(i + 1) % 4, 0] * xy[i, 1] for i in range(4))
        min_signed_area = min(min_signed_area, float(s_area))
        total_signed_area += float(s_area)
        lens = [_edge_len(conn[i], conn[(i + 1) % 4]) for i in range(4)]
        if min(lens) > 0:
            max_aspect = max(max_aspect, max(lens) / min(lens))
        for xi, eta in gps:
            dN = 0.25 * np.array([
                [-(1.0 - eta), (1.0 - eta), (1.0 + eta), -(1.0 + eta)],
                [-(1.0 - xi), -(1.0 + xi), (1.0 + xi), (1.0 - xi)],
            ], dtype=float)
            detJ = float(np.linalg.det(dN @ xy))
            min_det_j = min(min_det_j, detJ)
            if detJ <= 0.0:
                neg_det_j_count += 1
        if _check_slit(conn):
            slit_crossings += 1
        for i in range(4):
            a, b = conn[i], conn[(i + 1) % 4]
            key = (min(a, b), max(a, b))
            edge_count[key] = edge_count.get(key, 0) + 1
            dir_edges.append((a, b))

    for eid, conn in sorted(tris.items()):
        xy = np.array([nodes[n] for n in conn], dtype=float)
        s_area = 0.5 * ((xy[1, 0] - xy[0, 0]) * (xy[2, 1] - xy[0, 1]) - (xy[2, 0] - xy[0, 0]) * (xy[1, 1] - xy[0, 1]))
        min_signed_area = min(min_signed_area, float(s_area))
        total_signed_area += float(s_area)
        min_det_j = min(min_det_j, float(2.0 * s_area))
        if s_area <= 0.0:
            neg_det_j_count += 1
        lens = [_edge_len(conn[i], conn[(i + 1) % 3]) for i in range(3)]
        if min(lens) > 0:
            max_aspect = max(max_aspect, max(lens) / min(lens))
        if _check_slit(conn):
            slit_crossings += 1
        for i in range(3):
            a, b = conn[i], conn[(i + 1) % 3]
            key = (min(a, b), max(a, b))
            edge_count[key] = edge_count.get(key, 0) + 1
            dir_edges.append((a, b))

    # Exclude internal 2:1 tied edges (p1,p2), (h,p1), (h,p2) when extracting geometric exterior & void boundaries
    tied_edges: Set[Tuple[int, int]] = set()
    for tie in hanging_ties or []:
        h_n, p1, p2 = int(tie[0]), int(tie[1]), int(tie[2])
        for a, b in ((p1, p2), (h_n, p1), (h_n, p2)):
            tied_edges.add((min(a, b), max(a, b)))

    bnd_edges = [
        (a, b) for (a, b) in dir_edges
        if edge_count[(min(a, b), max(a, b))] == 1 and (min(a, b), max(a, b)) not in tied_edges
    ]
    adj: Dict[int, List[int]] = {}
    for a, b in bnd_edges:
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
    visited: Set[int] = set()
    hole_loops: List[Dict[str, Any]] = []
    outer_bbox_loops = 0
    for start in sorted(adj):
        if start in visited:
            continue
        comp: List[int] = []
        stack = [start]
        visited.add(start)
        while stack:
            u = stack.pop()
            comp.append(u)
            for v in adj.get(u, []):
                if v not in visited:
                    visited.add(v)
                    stack.append(v)
        xs = [nodes[n][0] for n in comp]
        ys = [nodes[n][1] for n in comp]
        xmin, xmax, ymin, ymax = min(xs), max(xs), min(ys), max(ys)
        touches_outer = (xmin <= 1e-6 or xmax >= 1.0 - 1e-6 or ymin <= 1e-6 or ymax >= 1.0 - 1e-6)
        if touches_outer:
            outer_bbox_loops += 1
        else:
            cx, cy = 0.5 * (xmin + xmax), 0.5 * (ymin + ymax)
            radii = [math.hypot(nodes[n][0] - cx, nodes[n][1] - cy) for n in comp]
            hole_loops.append({
                "n_boundary_nodes": len(comp),
                "center_x_mm": round(cx, 6),
                "center_y_mm": round(cy, 6),
                "mean_radius_mm": round(sum(radii) / len(radii), 6),
                "radius_spread_mm": round(max(radii) - min(radii), 6),
            })
    hole_loops.sort(key=lambda h: (h["center_x_mm"], h["center_y_mm"]))
    return {
        "n_quads": len(quads),
        "n_tris": len(tris),
        "min_signed_gp_detJ": float(min_det_j),
        "nonpositive_jacobian_count": int(neg_det_j_count),
        "min_signed_elem_area_mm2": float(min_signed_area),
        "total_signed_domain_area_mm2": float(total_signed_area),
        "max_edge_aspect_ratio": float(max_aspect),
        "slit_crossing_elements": int(slit_crossings),
        "outer_boundary_components": int(outer_bbox_loops),
        "interior_void_loop_count": len(hole_loops),
        "interior_void_loops": hole_loops,
    }


def _verify_fix13_on_benchmark(
    mesh: Dict[str, Any],
    *,
    slit_y: float | None,
    slit_a0: float | None,
    seed_points: List[Tuple[float, float, float]],
    expected_interior_voids: int,
    fix_top_u1: bool,
) -> Dict[str, Any]:
    """Run offline synthetic geometry & signed-Jacobian FIX-13 prolongation check (NOT physical F1852 donor qualification)."""
    nodes, quads, tris = mesh["nodes"], mesh["quads"], mesh["tris"]
    coarse_geom = _audit_mesh_signed_jacobians_and_topology(nodes, quads, tris, slit_y=slit_y, slit_a0=slit_a0)
    assert coarse_geom["nonpositive_jacobian_count"] == 0, coarse_geom
    assert coarse_geom["slit_crossing_elements"] == 0, coarse_geom
    assert coarse_geom["interior_void_loop_count"] == expected_interior_voids, coarse_geom

    bot, top, pin = bld._extract_boundary_sets(nodes, 1.0)
    d_nodal: Dict[int, float] = {}
    for nid, (x, y) in nodes.items():
        val = 0.0
        for sx, sy, rad in seed_points:
            r2 = ((x - sx) / rad) ** 2 + ((y - sy) / rad) ** 2
            val = max(val, 0.56 * float(pow(2.718281828459045, -r2)))
        d_nodal[nid] = min(1.0, val)
    gp_h = {(eid, g): 0.0 for eid in quads for g in range(1, 5)}
    gp_h.update({(eid, 1): 0.0 for eid in tris})
    u_nodal = {nid: (0.0, 0.005 * xy[1]) for nid, xy in nodes.items()}
    marked = refiner.select_causal_refinement_eids(nodes, quads, tris, d_nodal, gp_h, d_thresh=0.15, halo_rings=1)
    assert len(marked) > 0, "Expected non-empty causal marking on seed"

    ref = refiner.refine_donor_space_conforming_2to1(
        nodes, quads, tris, marked,
        d_by_nid=d_nodal, u_by_nid=u_nodal, lb_by_nid=d_nodal, gp_h_by_elem=gp_h,
        top_nids=set(top), bottom_nids=set(bot), pin_nids={pin},
        elem_levels={eid: 0 for eid in {**quads, **tris}},
        slit_y=slit_y, slit_a0=slit_a0,
    )
    cert = refiner.certify_hierarchical_continuum_preservation(nodes, quads, tris, d_nodal, ref)
    assert cert["status"] == "CERTIFIED" and cert["certified_area_fraction"] == 1.0, cert
    assert ref["stats"]["undercut_violations"] == 0

    ref_geom = _audit_mesh_signed_jacobians_and_topology(
        ref["nodes"], ref["quads"], ref["tris"],
        slit_y=slit_y, slit_a0=slit_a0, hanging_ties=ref["hanging_ties"],
    )
    assert ref_geom["nonpositive_jacobian_count"] == 0, ref_geom
    assert ref_geom["slit_crossing_elements"] == 0, ref_geom
    assert ref_geom["interior_void_loop_count"] == expected_interior_voids, ref_geom
    assert abs(ref_geom["total_signed_domain_area_mm2"] - coarse_geom["total_signed_domain_area_mm2"]) <= 1.0e-9, (
        coarse_geom["total_signed_domain_area_mm2"], ref_geom["total_signed_domain_area_mm2"]
    )
    # Check every coarse interior void center remains preserved with zero void-bridging elements inside any hole
    void_bridging_elems = 0
    for h in coarse_geom["interior_void_loops"]:
        hx, hy, hr = h["center_x_mm"], h["center_y_mm"], h["mean_radius_mm"]
        for conn in list(ref["quads"].values()) + list(ref["tris"].values()):
            cx = sum(ref["nodes"][n][0] for n in conn) / len(conn)
            cy = sum(ref["nodes"][n][1] for n in conn) / len(conn)
            if math.hypot(cx - hx, cy - hy) < 0.85 * hr:
                void_bridging_elems += 1
    assert void_bridging_elems == 0, f"Void-bridging elements detected: {void_bridging_elems}"

    return {
        "classification": "SYNTHETIC_GEOMETRY_AND_SIGNED_JACOBIAN_PROLONGATION_TEST_NOT_PHYSICAL_DONOR",
        "coarse_nodes": len(nodes),
        "coarse_elems": len(quads) + len(tris),
        "marked_eids": len(marked),
        "refined_nodes": len(ref["nodes"]),
        "refined_elems": len(ref["quads"]) + len(ref["tris"]),
        "hanging_ties": len(ref["hanging_ties"]),
        "continuum_cert_status": cert["status"],
        "certified_area_fraction": cert["certified_area_fraction"],
        "max_abs_prolongation_delta_d": cert["max_abs_delta_d"],
        "coarse_geometry_audit": coarse_geom,
        "refined_geometry_audit": ref_geom,
        "domain_area_conservation_diff_mm2": abs(
            ref_geom["total_signed_domain_area_mm2"] - coarse_geom["total_signed_domain_area_mm2"]
        ),
        "void_bridging_elements": int(void_bridging_elems),
    }


def _build_two_stage_exp5_r1_donor_pkg(
    *,
    pkg_id: str,
    job_base: str,
    source_inp_rel: str,
    remote_base: str,
    l0_mm: float,
    u2_step1: float,
    u2_step2: float,
    walltime_h: int,
    fix_top_u1: bool,
    campaign_id: str,
) -> Dict[str, Any]:
    uel_path = nad.verify_pinned_exp_v5_r1()
    mesh = sba.load_physical_mesh(REPO_ROOT / source_inp_rel)
    nodes, quads, tris = mesh["nodes"], mesh["quads"], mesh["tris"]
    bot, top, pin = bld._extract_boundary_sets(nodes, 1.0)
    zero_lb = {nid: 0.0 for nid in nodes}
    pkg_dir = nad.OUT_PKG_ROOT / pkg_id
    out: Dict[str, Any] = {
        "package_id": pkg_id,
        "source_inp_rel": source_inp_rel,
        "source_inp_sha256": hashlib.sha256((REPO_ROOT / source_inp_rel).read_bytes()).hexdigest().upper(),
        "uel_rel": nad.EXP_V5_R1_REL,
        "uel_sha256": nad.EXP_V5_R1_SHA256,
        "independent_of_1429337": True,
        "stages": {},
    }
    for role, is_dc in (("dc", True), ("solve", False)):
        sdir = pkg_dir / role
        sdir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / bld.NOTIF_SH_REL, sdir / "job_notifications.sh")
        shutil.copy2(REPO_ROOT / bld.GUARD_PY_REL, sdir / "n2_execution_guard.py")
        shutil.copy2(uel_path, sdir / uel_path.name)

        inp_p = sdir / f"{job_base}.inp"
        dstats = nad.write_exp_v5_r1_deck(
            inp_p, nodes, quads, tris,
            bottom_nids=bot, top_nids=top, pin_nid=pin,
            rp_coords=(0.5, 1.0), l0_mm=l0_mm, gc_kn_mm=0.0027,
            fix_top_u1=fix_top_u1, hanging_ties=None,
            d_by_nid=None, gp_h_by_elem=None,
            step_mode="DONOR_STATIC_TO_RIKS",
            u2_step1=u2_step1, u2_step2=u2_step2, job_label=job_base,
            freq_dat_phys=5,
        )
        jid = f"{job_base}_DC" if is_dc else job_base
        rdir = f"{remote_base}_{role}"
        csum = nad.write_exp_v5_r1_contract_files(
            sdir,
            job_name=jid,
            inp_sha256_upper=dstats["inp_sha256"].upper(),
            nodes=nodes, quads=quads, tris=tris, lb_by_nid=zero_lb,
            mode="FRESH",
            campaign_id=campaign_id,
            operation_id=f"{campaign_id}_{role.upper()}",
            attempt_id=f"{jid.lower()}-0001",
            auth_id=f"{jid}-AUTH-0001",
        )
        pbs_name = f"submit_{jid}.pbs"
        pbs_p = sdir / pbs_name
        pbs_sha = bld.write_exp_v5_pbs(
            pbs_p, job_base, rdir, inp_p.name, uel_path.name,
            walltime_hours=(1 if is_dc else walltime_h),
            reservation_id=f"RES-{jid}-0001",
            datacheck=is_dc,
            solve_job_for_dc=(job_base if is_dc else None),
            emit_verify_datacheck=is_dc,
            expected_inp_sha256=dstats["inp_sha256"].upper(),
            expected_uel_sha256=nad.EXP_V5_R1_SHA256,
        )
        files = {
            inp_p.name: dstats["inp_sha256"],
            uel_path.name: nad.sha256_lower(sdir / uel_path.name),
            "job_notifications.sh": nad.sha256_lower(sdir / "job_notifications.sh"),
            "n2_execution_guard.py": nad.sha256_lower(sdir / "n2_execution_guard.py"),
            pbs_name: pbs_sha,
        }
        files.update(csum["contract_files"])
        mpath = sdir / f"M1_{jid}_MANIFEST.json"
        mpath_rel = str(mpath.relative_to(REPO_ROOT)).replace("\\", "/")
        qsub_cmd = (
            f'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 '
            f'-RemoteCommand "qsub -q entry_imfdfkmq {rdir}/{pbs_name}"'
        )
        qsub_cmd_sha = hashlib.sha256(qsub_cmd.encode("utf-8")).hexdigest().lower()
        ctrl_entry = (
            f'powershell -NoProfile -ExecutionPolicy Bypass -File .\\scripts\\hpc\\Invoke-Mode1Execution.ps1 '
            f'-ManifestPath {mpath_rel}'
        )
        man = {
            "adapter": "mode1-exp-v5-g0-patch-v1",
            "batch_name": f"M1_{jid}",
            "scientific_scope": "MODE1",
            "technical_stage": "C1-2",
            "campaign_id": campaign_id,
            "operation_id": f"{campaign_id}_{role.upper()}",
            "g0_qualification_contract": f"{jid}_EXACT_BINDING_V1",
            "stage": (1 if is_dc else 2),
            "stage_kind": ("HOLD_DATACHECK" if is_dc else "DONOR_SOLVE"),
            "stage_job_name": jid,
            "remote_run_dir": rdir,
            "controller_entrypoint": ctrl_entry,
            "direct_qsub_prohibited": True,
            "purpose": (
                f"EXP_V5_R1 Stage-1 DATACHECK ({jid}): verify Abaqus 2023 datacheck, obstacle binding, and zero errors"
                if is_dc else
                f"EXP_V5_R1 Stage-2 SOLVE ({jid}): generate authentic committed-obstacle physical donor state"
            ),
            "acceptance": (
                "Stage-1 DC Exit 0 + ANALYSIS DATACHECK COMPLETE + G0_EXP5_DATACHECK_RECEIPT passed=true + zero Abaqus errors"
                if is_dc else
                "Stage-2 SOLVE Exit 0 + ANALYSIS COMPLETE + fail-closed parser/IMIX8/coupled equilibrium/bounds/irreversibility PASS"
            ),
            "acceptance_criteria": [
                "Stage-1 DC Exit 0 + ANALYSIS DATACHECK COMPLETE + G0_EXP5_DATACHECK_RECEIPT passed=true + zero Abaqus errors"
                if is_dc else
                "Stage-2 SOLVE Exit 0 + ANALYSIS COMPLETE + fail-closed parser/IMIX8/coupled equilibrium/bounds/irreversibility PASS"
            ],
            "max_submissions": 1,
            "automatic_retry": False,
            "uel_source": nad.EXP_V5_R1_REL,
            "uel_sha256": nad.EXP_V5_R1_SHA256,
            "uel_content_anchor_sha256": nad.EXP_V5_R1_ANCHOR,
            "launched_deck_sha256": dstats["inp_sha256"].upper(),
            "canonical_mesh_sha256": csum["mesh_sha256"],
            "nphys": csum["nphys"],
            "nnode": csum["nnode"],
            "schema": "A6CBSTATE_v3",
            "marker_bytes": 4,
            "attempt_id": f"{jid.lower()}-0001",
            "auth_id": f"{jid}-AUTH-0001",
            "reservation_id": f"RES-{jid}-0001",
            "deck_stats": dstats,
            "contract_summary": csum,
            "files": files,
            "jobs": [{
                "id": jid, "job_kind": ("DATACHECK" if is_dc else "SOLVE"),
                "execution_mode": ("DATACHECK" if is_dc else "SOLVE"),
                "datacheck": f"{job_base}_DC.dat", "input": inp_p.name,
                "user_subroutine": uel_path.name, "pbs": pbs_name,
                "command": qsub_cmd,
                "command_sha256": qsub_cmd_sha,
                "cpus": 1, "memory_gb": 16, "walltime_hours": (1 if is_dc else walltime_h),
                "queue": "entry_imfdfkmq", "execution": "single-rank serial",
                "mpi": False, "smp": False, "depends_on": [],
                "max_submissions": 1,
                "purpose": (
                    f"EXP_V5_R1 Stage-1 DATACHECK ({jid}): verify Abaqus 2023 datacheck, obstacle binding, and zero errors"
                    if is_dc else
                    f"EXP_V5_R1 Stage-2 SOLVE ({jid}): generate authentic committed-obstacle physical donor state"
                ),
            }],
        }
        assert b"\r" not in pbs_p.read_bytes(), f"CRLF detected in PBS script: {pbs_p}"
        mpath.write_text(json.dumps(man, indent=2) + "\n", encoding="utf-8")
        out["stages"][role] = {
            "manifest": str(mpath.relative_to(REPO_ROOT)).replace("\\", "/"),
            "manifest_sha256": nad.sha256_upper(mpath),
            "inp_sha256": dstats["inp_sha256"].upper(),
            "pbs_sha256": pbs_sha.upper(),
        }
    return out


def main() -> int:
    # 1. Case 2 upgraded EXP_V5_R1 donor + FIX-13 off-axis hole adapter verification
    c2_rel = "models/pandey_kumar_mode1/292_method_c_case2/PK_METHOD_C_CASE2_COARSE_JOB1.inp"
    c2_pkg = _build_two_stage_exp5_r1_donor_pkg(
        pkg_id="P1_case2_c00_exp5_r1_donor",
        job_base="PK_C2_C00_EXP5R1_DONOR",
        source_inp_rel=c2_rel,
        remote_base="/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor",
        l0_mm=0.0075, u2_step1=0.0050, u2_step2=0.0100, walltime_h=4,
        fix_top_u1=True, campaign_id="CROSSBENCH_EXP_V5_R1_P1_CASE2",
    )
    c2_fix13 = _verify_fix13_on_benchmark(
        sba.load_physical_mesh(REPO_ROOT / c2_rel),
        slit_y=0.5, slit_a0=0.5,
        seed_points=[(0.505, 0.500, 0.055)],
        expected_interior_voids=1,
        fix_top_u1=True,
    )
    c2_pkg["fix13_offline_adapter_verification"] = c2_fix13

    # 2. Canonical Seven-Hole Case 4 EXP_V5_R1 donor + multi-front FIX-13 adapter verification
    c4_rel = "models/pandey_kumar_mode1/218_f1726_seven_hole_study/PK_F1726_SEVEN_HOLE_COARSE.inp"
    c4_pkg = _build_two_stage_exp5_r1_donor_pkg(
        pkg_id="P2_case4_exp5_r1_seven_hole",
        job_base="PK_C4_EXP5R1_SEVENHOLE_DONOR",
        source_inp_rel=c4_rel,
        remote_base="/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole",
        l0_mm=0.0080, u2_step1=0.0050, u2_step2=0.0120, walltime_h=4,
        fix_top_u1=False, campaign_id="CROSSBENCH_EXP_V5_R1_P2_CASE4_SEVENHOLE",
    )
    # Multi-front near-ligament seeds matching canonical 7-hole coordinates (holes around (0.15,0.40),(0.50,0.55),(0.85,0.50))
    c4_fix13 = _verify_fix13_on_benchmark(
        sba.load_physical_mesh(REPO_ROOT / c4_rel),
        slit_y=None, slit_a0=None,
        seed_points=[(0.25, 0.40, 0.055), (0.60, 0.55, 0.055), (0.75, 0.50, 0.055)],
        expected_interior_voids=7,
        fix_top_u1=False,
    )
    c4_pkg["fix13_sevenhole_multifront_verification"] = c4_fix13

    summary = {
        "schema": "WORKSTREAM3_CASE2_AND_CANONICAL_SEVENHOLE_CASE4_EXP5R1_V1",
        "independent_of_1429337": True,
        "case2_exp5_r1": c2_pkg,
        "case4_seven_hole_exp5_r1": c4_pkg,
    }
    out_p = THIS_DIR / "WORKSTREAM3_CASE2_AND_CASE4_SEVENHOLE_BUILD.json"
    out_p.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
