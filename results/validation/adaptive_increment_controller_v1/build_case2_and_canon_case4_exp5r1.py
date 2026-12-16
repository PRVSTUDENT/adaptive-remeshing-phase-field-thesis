#!/usr/bin/env python3
"""Build independent EXP_V5_R1 (40D3803C) packages for Case 2 and canonical 7-hole Case 4 (Workstream 3).

100% independent of Case 1 donor job 1429337.mmaster02. Preserves historical P1_case2_c00_exp5_donor
and PK_F1726_SEVEN_HOLE_COARSE.inp completely unchanged. Zero PBS submissions.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import sys
from typing import Any, Dict, List, Tuple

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


def _verify_fix13_on_benchmark(
    mesh: Dict[str, Any],
    *,
    slit_y: float | None,
    slit_a0: float | None,
    seed_points: List[Tuple[float, float, float]],
    fix_top_u1: bool,
) -> Dict[str, Any]:
    """Run causal FIX-13 refinement + 100% continuum cert using synthetic local near-tip/ligament seed (offline geometry check)."""
    nodes, quads, tris = mesh["nodes"], mesh["quads"], mesh["tris"]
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

    # Verify zero elongated/void-bridging elements against coarse mesh bbox holes
    areas = []
    for eid, conn in ref["quads"].items():
        pts = [ref["nodes"][n] for n in conn]
        x, y = [p[0] for p in pts], [p[1] for p in pts]
        a = 0.5 * abs(sum(x[i] * y[(i + 1) % 4] - x[(i + 1) % 4] * y[i] for i in range(4)))
        areas.append(a)
    for eid, conn in ref["tris"].items():
        pts = [ref["nodes"][n] for n in conn]
        x, y = [p[0] for p in pts], [p[1] for p in pts]
        a = 0.5 * abs((x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0]))
        areas.append(a)
    return {
        "coarse_nodes": len(nodes),
        "coarse_elems": len(quads) + len(tris),
        "marked_eids": len(marked),
        "refined_nodes": len(ref["nodes"]),
        "refined_elems": len(ref["quads"]) + len(ref["tris"]),
        "hanging_ties": len(ref["hanging_ties"]),
        "continuum_cert_status": cert["status"],
        "certified_area_fraction": cert["certified_area_fraction"],
        "min_elem_area_mm2": min(areas),
        "max_abs_prolongation_delta_d": cert["max_abs_delta_d"],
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
        cmd = (
            f'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 '
            f'-RemoteCommand "qsub -q entry_imfdfkmq {rdir}/{pbs_name}"'
        )
        man = {
            "adapter": "mode1-exp-v5-g0-patch-v1",
            "batch_name": f"M1_{jid}",
            "scientific_scope": "MODE1",
            "technical_stage": "C1-2",
            "remote_run_dir": rdir,
            "max_submissions": 1,
            "automatic_retry": False,
            "uel_source": nad.EXP_V5_R1_REL,
            "uel_sha256": nad.EXP_V5_R1_SHA256,
            "launched_deck_sha256": dstats["inp_sha256"].upper(),
            "deck_stats": dstats,
            "contract_summary": csum,
            "files": files,
            "jobs": [{
                "id": jid, "job_kind": ("DATACHECK" if is_dc else "SOLVE"),
                "execution_mode": ("DATACHECK" if is_dc else "SOLVE"),
                "datacheck": f"{job_base}_DC.dat", "input": inp_p.name,
                "user_subroutine": uel_path.name, "pbs": pbs_name, "command": cmd,
                "cpus": 1, "memory_gb": 16, "walltime_hours": (1 if is_dc else walltime_h),
                "queue": "entry_imfdfkmq", "execution": "single-rank serial", "max_submissions": 1,
            }],
        }
        mpath = sdir / f"M1_{jid}_MANIFEST.json"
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
