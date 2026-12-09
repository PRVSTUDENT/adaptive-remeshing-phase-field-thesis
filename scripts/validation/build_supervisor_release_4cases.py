# -*- coding: utf-8 -*-
"""
Build & Harden 4-Benchmark Supervisor Release Package:
  release/Adaptive_Remeshing_PFF/

Closes Muse findings RELEASE-G01 through RELEASE-G13:
  - G01/G02: Exact executed benchmark geometry (all 7 individual Case 4 holes & radii,
             Case 2 hole (0.65,0.65), Case 3 central hole (36.5,51.0)) and executed *UEL PROPERTY
             material constants (Case 4 l0=0.0080 mm; Case 3 historical/improved l0=0.285 vs
             conventional 1425066 l0=0.150 explicitly documented).
  - G03/G04/G05/G06: Standalone portable dependency closure (no private repo imports in
             portable_state_transfer.py; original verbatim orchestrators preserved under
             original_source/ alongside portable release-relative adapters; explicit --cpus,
             --uel, --abaqus-cmd propagation; conventional deck generator + exact bundled inputs).
  - G07/G08/G09/G10/G11/G12/G13: Chronological frame_manifest.json per benchmark (sorted by
             integer cycle/step/inc), strict node/mesh binding (no silent zip drops), full
             multi-cycle mesh/damage/overlay/before-after rendering + integrated FFmpeg MP4
             generation, corrected W_ext vs (E_total - E_initial) energy balance with signed/
             absolute/normalized residuals, honest COMPLETE / PARTIAL_REFERENCE_AVAILABILITY /
             FAILED statuses, and full provenance RELEASE_MANIFEST.json.

Zero PBS submissions executed. Zero external sharing or emailing.
"""
from __future__ import division, print_function

import hashlib
import json
import os
import shutil
import subprocess
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REL_ROOT = os.path.join(REPO_ROOT, "release", "Adaptive_Remeshing_PFF")

SUBDIRS_14 = [
    "geometry", "input_files", "initial_mesh", "adaptive_meshes",
    "phase_field_damage", "mesh_damage_overlays", "remesh_before_after",
    "crack_path", "load_displacement", "energy_balance",
    "computational_cost", "animations", "raw_data", "validation",
]


def git_head_sha():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, text=True).strip()
    except Exception:
        return "UNKNOWN"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for ch in iter(lambda: fh.read(65536), b""):
            h.update(ch)
    return h.hexdigest().upper()


def safe_copy(src_rel, dst_rel, manifest_entries, missing_list, role, job_ids=None, impl_ver="historical"):
    src = os.path.join(REPO_ROOT, src_rel)
    dst = os.path.join(REL_ROOT, dst_rel)
    if not os.path.isfile(src):
        missing_list.append({
            "target": dst_rel.replace("\\", "/"),
            "source": src_rel.replace("\\", "/"),
            "role": role,
            "status": "MISSING_IN_LOCAL_REPO",
        })
        return None
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)
    h = sha256_file(dst)
    manifest_entries.append({
        "release_path": dst_rel.replace("\\", "/"),
        "source_repo_path": src_rel.replace("\\", "/"),
        "original_sha256": h,
        "release_sha256": h,
        "role": role,
        "implementation_version": impl_ver,
        "job_ids": list(job_ids or []),
        "bytes": os.path.getsize(dst),
    })
    return h


def write_text(rel_path, content, manifest_entries, role, impl_ver="release_v2"):
    dst = os.path.join(REL_ROOT, rel_path)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(content)
    h = sha256_file(dst)
    manifest_entries.append({
        "release_path": rel_path.replace("\\", "/"),
        "source_repo_path": "generated_by_build_supervisor_release_4cases.py",
        "original_sha256": h,
        "release_sha256": h,
        "role": role,
        "implementation_version": impl_ver,
        "job_ids": [],
        "bytes": os.path.getsize(dst),
    })
    return h


def build_verified_configs(manifest_entries):
    """RELEASE-G01 & RELEASE-G02: Every value verified directly against executed .inp decks & mesh sources."""
    configs = {
        "config/case1_mode1.json": {
            "release_id": "Case_1",
            "internal_repo_id": "Case_1",
            "verified_against_executed_decks": [
                "models/computational_cost_analysis/case1/method_c/PK_METHOD_C_CASE1_COARSE_JOB1.inp",
                "models/computational_cost_analysis/case1/normal/PK_COST_CASE1_NORMAL.inp",
            ],
            "title": "Mode-I Single-Edge-Notched Plate (Pandey & Kumar 2025 Sec. 4.1)",
            "geometry_mm": {
                "width": 1.0, "height": 1.0, "thickness": 1.0,
                "notch_a": 0.5, "notch_y": 0.5, "holes": [],
            },
            "material": {
                "E_kN_mm2": 210.0, "nu": 0.30, "Gc_kN_mm": 0.0027,
                "l0_mm": 0.0075, "k_res": 1.0e-7, "plane_strain": True,
            },
            "loading_and_bc": "Bottom edge fixed (u1=u2=0); top edge uniform vertical pull u2 (EDGE_PULL).",
            "implementations": {
                "historical": {
                    "status": "HISTORICAL_COMPLETED_HPC_AND_LOCAL",
                    "uel": "uel/f42_mixed_uel_historical.for",
                    "initial_inp": "benchmarks/Case_1/PK_METHOD_C_CASE1_COARSE_JOB1.inp",
                    "mesh_generator": "benchmarks/Case_1/original_source/generate_case1_adaptive_corridor_mesh.py",
                    "orchestrator": "benchmarks/Case_1/original_source/case1_single_job_orchestrator.py",
                    "default_cpus": 1,
                },
                "conventional": {
                    "status": "REFERENCE_DECK_GENERATOR_BUNDLED",
                    "uel": "uel/f42_mixed_uel_historical.for",
                    "inp": "benchmarks/Case_1/PK_METHOD_C_CASE1_COARSE_JOB1.inp",
                    "full_area_generator": "benchmarks/conventional_generator/generate_normal_decks.py",
                    "reference_jobs": ["1425354 (full-area 31,227 elems)", "normal cost baseline (30,056 elems)"],
                    "default_cpus": 1,
                },
            },
            "reference_results_dir": "reference_results/Case_1",
        },
        "config/case2_off_axis_hole.json": {
            "release_id": "Case_2",
            "internal_repo_id": "Case_2",
            "verified_against_executed_decks": [
                "models/computational_cost_analysis/case2/method_c/PK_METHOD_C_CASE2_COARSE_JOB1.inp",
                "models/computational_cost_analysis/case2/normal/PK_COST_CASE2_NORMAL.inp",
                "models/computational_cost_analysis/case2/method_c/generate_case2_adaptive_corridor_mesh.py",
            ],
            "title": "Mode-I Edge-Notched Plate with Off-Axis Hole (Case 2)",
            "geometry_mm": {
                "width": 1.0, "height": 1.0, "thickness": 1.0,
                "notch_a": 0.5, "notch_y": 0.5,
                "holes": [{"name": "off_axis_hole", "x_mm": 0.65, "y_mm": 0.65, "radius_mm": 0.10}],
            },
            "material": {
                "E_kN_mm2": 210.0, "nu": 0.30, "Gc_kN_mm": 0.0027,
                "l0_mm": 0.0075, "k_res": 1.0e-7, "plane_strain": True,
            },
            "loading_and_bc": "Bottom edge fixed (u1=u2=0); top edge uniform vertical pull u2 (EDGE_PULL).",
            "implementations": {
                "historical": {
                    "status": "HISTORICAL_COMPLETED_HPC_1425064",
                    "uel": "uel/f42_mixed_uel_historical.for",
                    "initial_inp": "benchmarks/Case_2/PK_METHOD_C_CASE2_COARSE_JOB1.inp",
                    "adaptive_phys_inp": "benchmarks/Case_2/PK_METHOD_C_CASE2_ADAPTIVE_PHYS.inp",
                    "mesh_generator": "benchmarks/Case_2/original_source/generate_case2_adaptive_corridor_mesh.py",
                    "orchestrator": "benchmarks/Case_2/original_source/case2_single_job_orchestrator.py",
                    "default_cpus": 1,
                },
                "conventional": {
                    "status": "REFERENCE_DECK_GENERATOR_BUNDLED",
                    "uel": "uel/f42_mixed_uel_historical.for",
                    "inp": "benchmarks/Case_2/PK_METHOD_C_CASE2_COARSE_JOB1.inp",
                    "full_area_generator": "benchmarks/conventional_generator/generate_normal_decks.py",
                    "reference_jobs": ["1425355", "1425704 (PK_NORM_C2_RIKS, 33,085 elems)"],
                    "default_cpus": 1,
                },
            },
            "reference_results_dir": "reference_results/Case_2",
        },
        "config/case3_notch_holes.json": {
            "release_id": "Case_3",
            "internal_repo_id": "Case_3",
            "verified_against_executed_decks": [
                "models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_COARSE_JOB1.inp",
                "results/validation/evidence_stage_n1_imfd026_r1/PK_C3_STAGE_N1_C0_CONSTR.inp",
                "models/computational_cost_analysis/case3/method_c/generate_case3_adaptive_corridor_mesh.py",
                "models/computational_cost_analysis/case3/normal/PK_COST_CASE3_NORMAL.inp",
            ],
            "title": "Mode-I Notched Plate with Three Holes (Pandey & Kumar 2025 Sec. 4.3)",
            "geometry_mm": {
                "width": 65.0, "height": 120.0, "thickness": 1.0,
                "notch_a": 10.0, "notch_y": 70.0, "notch_width": 0.20,
                "holes": [
                    {"name": "upper_pin", "x_mm": 20.0, "y_mm": 100.0, "radius_mm": 5.0},
                    {"name": "central_hole", "x_mm": 36.5, "y_mm": 51.0, "radius_mm": 10.0},
                    {"name": "lower_pin", "x_mm": 20.0, "y_mm": 20.0, "radius_mm": 5.0},
                ],
            },
            "material": {
                "E_kN_mm2": 210.0, "nu": 0.30, "Gc_kN_mm": 0.00228,
                "l0_mm": 0.285, "k_res": 1.0e-7, "plane_strain": True,
                "conventional_1425066_note": "Historical HPC normal deck PK_COST_CASE3_NORMAL.inp (job 1425066) used l0=0.1500 mm, Gc=0.002700 kN/mm and locked at u2=0.058 mm; historical adaptive (1425070/1425369/1425778) and improved constrained/INCR_U runs use l0=0.2850 mm, Gc=0.002280 kN/mm.",
            },
            "loading_and_bc": "Lower pin hole fixed (u1=u2=0); upper pin hole u1=0 with u2 coupled via *EQUATION to reference point N_RP (999999).",
            "implementations": {
                "historical": {
                    "status": "HISTORICAL_FULL_FRACTURE_COMPLETED_WITH_DOCUMENTED_LIMITATIONS",
                    "uel": "uel/f42_mixed_uel_historical.for",
                    "initial_inp": "benchmarks/Case_3/historical_successful/PK_METHOD_C_CASE3_COARSE_JOB1.inp",
                    "coarse_phys_inp": "benchmarks/Case_3/historical_successful/PK_METHOD_C_CASE3_COARSE_PHYS.inp",
                    "adaptive_phys_inp": "benchmarks/Case_3/historical_successful/PK_METHOD_C_CASE3_ADAPTIVE_PHYS.inp",
                    "mesh_generator": "benchmarks/Case_3/historical_successful/original_source/generate_case3_adaptive_corridor_mesh.py",
                    "orchestrator": "benchmarks/Case_3/historical_successful/original_source/case3_single_job_orchestrator.py",
                    "campaigns": ["1425070 (narrow-band 54 cycles)", "1425369/1425778 (expanded-band 60 cycles -> severance at x=65.0 mm)"],
                    "default_cpus": 1,
                },
                "improved": {
                    "status": "VERIFIED_INCR_U_CONTROL_A_1426917_AND_N0_RES_ACTIVE",
                    "uel": "uel/f42_mixed_uel_v3_r2_constrained.for",
                    "uel_virgin": "uel/f42_mixed_uel_v3_r2_constrained.for",
                    "uel_incr_u": "uel/f42_mixed_uel_v3_r2_incr_u.for",
                    "initial_inp": "benchmarks/Case_3/improved_incremental/PK_C3_N0_RES_DONOR.inp",
                    "control_a_inp": "benchmarks/Case_3/improved_incremental/PK_C3_CTRL_A_SAME_MESH_INCR_U.inp",
                    "evidence_jobs": ["N1 imfd026", "1426917.mmaster02 Control-A (+8.50e-14% Hold)", "1426933.mmaster02 N0_RES DC PASS", "1426939.mmaster02 N0_RES SOLVE"],
                    "default_cpus": 1,
                },
                "conventional": {
                    "status": "PARTIAL_HISTORICAL_REFERENCE",
                    "uel": "uel/f42_mixed_uel_historical.for",
                    "inp": "benchmarks/Case_3/historical_successful/PK_METHOD_C_CASE3_COARSE_JOB1.inp",
                    "full_area_generator": "benchmarks/conventional_generator/generate_normal_decks.py",
                    "reference_jobs": ["1425066 (locked at u2=0.058 mm)", "1425269 (narrow-band ODB 236 frames)"],
                    "default_cpus": 1,
                },
            },
            "reference_results_dir": "reference_results/Case_3",
        },
        "config/case4_seven_holes.json": {
            "release_id": "Case_4",
            "release_directory_name": "Case_4_Seven_Holes",
            "internal_repo_id": "Case_5",
            "verified_against_executed_decks": [
                "models/computational_cost_analysis/case5/method_c/PK_METHOD_C_CASE5_COARSE_JOB1.inp",
                "models/computational_cost_analysis/case5/normal/PK_COST_CASE5_NORMAL.inp",
                "models/computational_cost_analysis/case5/method_c/generate_case5_adaptive_corridor_mesh.py",
            ],
            "internal_repo_provenance_note": "Verified against executed .inp decks and mesh generator: internal Case_5 is Pandey & Kumar (2025) Sec. 4.6 Plate with Seven Holes (3 large holes r=0.10 mm + 4 small holes r=0.05 mm; executed l0=0.0080 mm in BOTH Method C and Normal decks). Strictly distinct from 5-hole pilot 207_f1714_five_hole_benchmark.",
            "title": "Plate with Seven Holes under Uniaxial Tension (Case 4; Internal Repo ID: Case 5)",
            "geometry_mm": {
                "width": 1.0, "height": 1.0, "thickness": 1.0,
                "hole_count": 7,
                "holes": [
                    {"name": "h1", "x_mm": 0.15, "y_mm": 0.40, "radius_mm": 0.10},
                    {"name": "h2", "x_mm": 0.50, "y_mm": 0.55, "radius_mm": 0.10},
                    {"name": "h3", "x_mm": 0.85, "y_mm": 0.50, "radius_mm": 0.10},
                    {"name": "h4", "x_mm": 0.30, "y_mm": 0.60, "radius_mm": 0.05},
                    {"name": "h5", "x_mm": 0.70, "y_mm": 0.60, "radius_mm": 0.05},
                    {"name": "h6", "x_mm": 0.40, "y_mm": 0.35, "radius_mm": 0.05},
                    {"name": "h7", "x_mm": 0.65, "y_mm": 0.35, "radius_mm": 0.05},
                ],
            },
            "material": {
                "E_kN_mm2": 210.0, "nu": 0.30, "Gc_kN_mm": 0.0027,
                "l0_mm": 0.0080, "k_res": 1.0e-7, "plane_strain": True,
            },
            "loading_and_bc": "Bottom edge fixed (u1=u2=0); top edge uniform vertical pull u2 (EDGE_PULL).",
            "implementations": {
                "historical": {
                    "status": "HISTORICAL_COMPLETED_LOCAL_R2_AND_HPC_NORMAL_1425705",
                    "uel": "uel/f42_mixed_uel_historical.for",
                    "initial_inp": "benchmarks/Case_4_Seven_Holes/PK_METHOD_C_CASE5_COARSE_JOB1.inp",
                    "adaptive_phys_inp": "benchmarks/Case_4_Seven_Holes/PK_METHOD_C_CASE5_ADAPTIVE_PHYS.inp",
                    "mesh_generator": "benchmarks/Case_4_Seven_Holes/original_source/generate_case5_adaptive_corridor_mesh.py",
                    "orchestrator": "benchmarks/Case_4_Seven_Holes/original_source/case5_single_job_orchestrator.py",
                    "default_cpus": 1,
                },
                "conventional": {
                    "status": "REFERENCE_DECK_GENERATOR_BUNDLED",
                    "uel": "uel/f42_mixed_uel_historical.for",
                    "inp": "benchmarks/Case_4_Seven_Holes/PK_METHOD_C_CASE5_COARSE_JOB1.inp",
                    "full_area_generator": "benchmarks/conventional_generator/generate_normal_decks.py",
                    "reference_jobs": ["1424423 (F1859_REF_C5)", "1425705 (PK_NORM_C5_RIKS, 155,054 elems, 430 incs)"],
                    "default_cpus": 1,
                },
            },
            "reference_results_dir": "reference_results/Case_4_Seven_Holes",
        },
    }
    for rel_p, obj in configs.items():
        write_text(rel_p, json.dumps(obj, indent=2) + "\n", manifest_entries, "verified_benchmark_config")


def build_portable_core(manifest_entries, missing_list):
    """RELEASE-G06: Standalone portable core with ZERO private-repository imports."""
    safe_copy("scripts/state_transfer/isoparametric_gp_transfer.py", "src/isoparametric_gp_transfer.py", manifest_entries, missing_list, "portable_gp_engine", impl_ver="shared_frozen")
    # Write self-contained portable wrapper that imports ONLY stdlib + numpy + local src/isoparametric_gp_transfer.py
    portable_wrapper = r'''# -*- coding: utf-8 -*-
"""
src/portable_state_transfer.py
==============================
Standalone, repository-independent state-transfer and mesh-audit API for
Adaptive_Remeshing_PFF (zero imports from private thesis development folders).
"""
import hashlib
import math
import os
import sys
import numpy as np

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import isoparametric_gp_transfer as gp_engine


def canonical_mesh_fingerprint(nodes, quads, tris, tol=1.0e-6):
    """Compute canonical SHA-256 fingerprint of physical mesh geometry & topology."""
    h = hashlib.sha256()
    for nid in sorted(nodes.keys()):
        x, y = nodes[nid]
        h.update(f"N:{int(nid)}:{round(float(x)/tol)}:{round(float(y)/tol)}\n".encode("ascii"))
    for eid in sorted(quads.keys()):
        h.update(("Q4:%d:%s\n" % (int(eid), ",".join(str(int(n)) for n in quads[eid]))).encode("ascii"))
    for eid in sorted(tris.keys()):
        h.update(("T3:%d:%s\n" % (int(eid), ",".join(str(int(n)) for n in tris[eid]))).encode("ascii"))
    return h.hexdigest().upper()


def transfer_gp_history_portable(donor_nodes, donor_quads, donor_tris, donor_h_gp, recv_nodes, recv_quads, recv_tris):
    """Standalone wrapper around frozen isoparametric_gp_transfer.py (6B421EB1...)."""
    donor_mesh = {"nodes": donor_nodes, "quads": donor_quads, "tris": donor_tris}
    recv_mesh = {"nodes": recv_nodes, "quads": recv_quads, "tris": recv_tris}
    return gp_engine.transfer_gp_history_isoparametric(donor_mesh, donor_h_gp, recv_mesh)


def verify_standalone_imports():
    """Confirm zero private repository dependencies are required."""
    return {
        "portable_state_transfer": "OK",
        "isoparametric_gp_transfer": os.path.basename(gp_engine.__file__),
        "numpy": np.__version__,
    }
'''
    write_text("src/__init__.py", "# Adaptive_Remeshing_PFF portable core\n", manifest_entries, "portable_core")
    write_text("src/portable_state_transfer.py", portable_wrapper, manifest_entries, "portable_core")


def build_hardened_visualization_suite(manifest_entries):
    """Closes RELEASE-G07, G08, G09, G11, G12."""
    extract_py = r'''#!/usr/bin/env python3
"""extract_results.py: Strict chronological dataset loader and frame-manifest parser."""
import csv
import json
import os


def load_case_reference_bundle(case_dir):
    out = {
        "case_dir": case_dir,
        "cost": None,
        "frame_manifest": None,
        "energy_files": [],
        "raw_files": [],
        "missing": [],
    }
    cost_dir = os.path.join(case_dir, "computational_cost")
    if os.path.isdir(cost_dir):
        for fn in sorted(os.listdir(cost_dir)):
            if fn.endswith(".json"):
                with open(os.path.join(cost_dir, fn), "r", encoding="utf-8") as fh:
                    out["cost"] = json.load(fh)
                break
    fm_path = os.path.join(case_dir, "raw_data", "frame_manifest.json")
    if os.path.isfile(fm_path):
        with open(fm_path, "r", encoding="utf-8") as fh:
            out["frame_manifest"] = json.load(fh)
    else:
        out["missing"].append("raw_data/frame_manifest.json not present")

    eng_dir = os.path.join(case_dir, "energy_balance")
    if os.path.isdir(eng_dir):
        for fn in sorted(os.listdir(eng_dir)):
            if fn.endswith(".csv"):
                rows = []
                with open(os.path.join(eng_dir, fn), "r", encoding="utf-8") as fh:
                    for r in csv.DictReader(fh):
                        rows.append({k.strip(): v.strip() for k, v in r.items() if k})
                out["energy_files"].append({"file": fn, "path": os.path.join(eng_dir, fn), "rows": rows})
    if not out["energy_files"]:
        out["missing"].append("energy_balance CSV not present in packaged reference_results (explicitly preserved as unavailable)")
    return out
'''

    mesh_img_py = r'''#!/usr/bin/env python3
"""generate_mesh_images.py: Strict Q4/T3 mesh & h/l0 renderer from .inp or cycle JSON."""
import json
import math
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection


def parse_inp_mesh(inp_path):
    nodes, quads, tris = {}, {}, {}
    mode = None
    with open(inp_path, "r", encoding="utf-8", errors="replace") as fh:
        for ln in fh:
            s = ln.strip()
            if not s or s.startswith("**"):
                continue
            su = s.upper()
            if su.startswith("*"):
                mode = None
                if su.startswith("*NODE") and not any(su.startswith(k) for k in ("*NODE OUTPUT", "*NODE PRINT", "*NODE FILE")):
                    mode = "NODE"
                elif su.startswith("*ELEMENT") and any(t in su for t in ("TYPE=U11", "TYPE=U1,", "TYPE=CPE4")):
                    if "UMATELEM" not in su and "OVERLAY" not in su:
                        mode = "Q4"
                elif su.startswith("*ELEMENT") and any(t in su for t in ("TYPE=U13", "TYPE=U3,", "TYPE=CPE3")):
                    if "UMATELEM" not in su and "OVERLAY" not in su:
                        mode = "T3"
                continue
            parts = [p.strip() for p in s.split(",") if p.strip()]
            if mode == "NODE" and len(parts) >= 3:
                nid = int(parts[0])
                if nid in nodes:
                    raise ValueError(f"Duplicate node ID {nid} in {inp_path}")
                nodes[nid] = (float(parts[1]), float(parts[2]))
            elif mode == "Q4" and len(parts) >= 5:
                eid = int(parts[0])
                if eid in quads:
                    raise ValueError(f"Duplicate quad ID {eid} in {inp_path}")
                quads[eid] = tuple(int(p) for p in parts[1:5])
            elif mode == "T3" and len(parts) >= 4:
                eid = int(parts[0])
                if eid in tris:
                    raise ValueError(f"Duplicate tri ID {eid} in {inp_path}")
                tris[eid] = tuple(int(p) for p in parts[1:4])
    return nodes, quads, tris


def load_cycle_json_mesh_and_damage(json_path):
    """Strict loader for authentic extracted cycle JSON (node_coords, elements, d_nodal)."""
    with open(json_path, "r", encoding="utf-8") as fh:
        obj = json.load(fh)
    raw_nodes = obj["node_coords"]
    raw_elems = obj["elements"]
    raw_d = obj["d_nodal"]
    nodes = {}
    if isinstance(raw_nodes, dict):
        for k, v in raw_nodes.items():
            nid = int(k)
            x, y = float(v[0]), float(v[1])
            if not (math.isfinite(x) and math.isfinite(y)):
                raise ValueError(f"Non-finite coordinate at node {nid} in {json_path}")
            nodes[nid] = (x, y)
    else:
        for idx, v in enumerate(raw_nodes, 1):
            nodes[idx] = (float(v[0]), float(v[1]))
    d_map = {}
    if isinstance(raw_d, dict):
        for k, v in raw_d.items():
            nid = int(k)
            fv = float(v)
            if not math.isfinite(fv):
                raise ValueError(f"Non-finite damage at node {nid} in {json_path}")
            d_map[nid] = fv
    else:
        for idx, v in enumerate(raw_d, 1):
            d_map[idx] = float(v)

    elems = []
    it = raw_elems.values() if isinstance(raw_elems, dict) else raw_elems
    for conn in it:
        c = [int(n) for n in conn]
        if len(c) not in (3, 4):
            raise ValueError(f"Unsupported element connectivity length {len(c)} in {json_path}")
        for n in c:
            if n not in nodes or n not in d_map:
                raise ValueError(f"RELEASE-G08 FAIL-CLOSED: missing node/damage binding for node {n} in {json_path}")
        elems.append(c)
    return nodes, elems, d_map, obj


def plot_mesh_polygons(nodes, elems, l0_mm, out_png, title, dpi=180, zoom=None):
    polys, vals = [], []
    for conn in elems:
        pts = [nodes[n] for n in conn]
        h = max(math.hypot(pts[(i + 1) % len(pts)][0] - pts[i][0], pts[(i + 1) % len(pts)][1] - pts[i][1]) for i in range(len(pts)))
        polys.append(pts)
        vals.append(h / float(l0_mm))
    vals = np.asarray(vals, dtype=np.float64)
    fig, ax = plt.subplots(figsize=(6.4, 5.6), dpi=dpi)
    pc = PolyCollection(polys, array=np.clip(vals, 0.0, 4.0), cmap="viridis_r", edgecolors=(0.15, 0.15, 0.15, 0.28), linewidths=0.2)
    pc.set_clim(0.0, 4.0)
    ax.add_collection(pc)
    xs = [p[0] for poly in polys for p in poly]
    ys = [p[1] for poly in polys for p in poly]
    ax.set_xlim(*(zoom[0] if zoom else (min(xs), max(xs))))
    ax.set_ylim(*(zoom[1] if zoom else (min(ys), max(ys))))
    ax.set_aspect("equal")
    ax.set_xlabel("x (mm)")
    ax.set_ylabel("y (mm)")
    ax.set_title(f"{title}\n{len(polys)} elems | min h/l0={vals.min():.3f}, median={np.median(vals):.3f} (l0={l0_mm} mm)")
    cb = plt.colorbar(pc, ax=ax, fraction=0.046, pad=0.03)
    cb.set_label("Element size h / l0 (color clipped at 4.0)")
    plt.tight_layout()
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    fig.savefig(out_png, dpi=dpi)
    plt.close(fig)
    return out_png


def plot_mesh_h_over_l0(inp_path, l0_mm, out_png, title, dpi=180, zoom=None):
    nodes, quads, tris = parse_inp_mesh(inp_path)
    elems = list(quads.values()) + list(tris.values())
    if not nodes or not elems:
        raise ValueError(f"Malformed or empty mesh in {inp_path}")
    return plot_mesh_polygons(nodes, elems, l0_mm, out_png, title, dpi=dpi, zoom=zoom)
'''

    damage_py = r'''#!/usr/bin/env python3
"""generate_damage_contours.py: Strict spatial phase-field damage contour renderer (RELEASE-G08)."""
import math
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from generate_mesh_images import parse_inp_mesh


def plot_damage_polygons(nodes, elems, d_map, out_png, title, dpi=180, mesh_overlay=True, zoom=None):
    polys, vals = [], []
    raw_node_vals = []
    for conn in elems:
        for n in conn:
            if n not in nodes or n not in d_map:
                raise ValueError(f"RELEASE-G08 FAIL-CLOSED: incomplete node/damage coverage for node {n}")
            dv = float(d_map[n])
            if not math.isfinite(dv):
                raise ValueError(f"RELEASE-G08 FAIL-CLOSED: non-finite damage at node {n}")
            raw_node_vals.append(dv)
        polys.append([nodes[n] for n in conn])
        vals.append(float(np.mean([d_map[n] for n in conn])))
    vals = np.asarray(vals, dtype=np.float64)
    raw_min, raw_max = float(min(raw_node_vals)), float(max(raw_node_vals))
    fig, ax = plt.subplots(figsize=(6.4, 5.6), dpi=dpi)
    ec = (0.35, 0.35, 0.35, 0.18) if mesh_overlay else "none"
    pc = PolyCollection(polys, array=np.clip(vals, 0.0, 1.0), cmap="inferno", edgecolors=ec, linewidths=0.18)
    pc.set_clim(0.0, 1.0)
    ax.add_collection(pc)
    xs = [p[0] for poly in polys for p in poly]
    ys = [p[1] for poly in polys for p in poly]
    ax.set_xlim(*(zoom[0] if zoom else (min(xs), max(xs))))
    ax.set_ylim(*(zoom[1] if zoom else (min(ys), max(ys))))
    ax.set_aspect("equal")
    ax.set_xlabel("x (mm)")
    ax.set_ylabel("y (mm)")
    ax.set_title(f"{title}\nElement-avg d(x,y) | {len(polys)} elems | raw nodal d=[{raw_min:.2e}, {raw_max:.4f}]")
    cb = plt.colorbar(pc, ax=ax, fraction=0.046, pad=0.03)
    cb.set_label("Phase-Field Damage d (display [0,1])")
    plt.tight_layout()
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    fig.savefig(out_png, dpi=dpi)
    plt.close(fig)
    return out_png


def plot_damage_from_npz(inp_path, npz_path, field_key, out_png, title, dpi=180, mesh_overlay=True, zoom=None):
    nodes, quads, tris = parse_inp_mesh(inp_path)
    elems = list(quads.values()) + list(tris.values())
    phase_nids_mesh = set(n for c in elems for n in c)
    z = np.load(npz_path)
    p_nids = [int(n) for n in z["phase_nids"]]
    if len(p_nids) != len(set(p_nids)):
        raise ValueError(f"Duplicate phase_nids in {npz_path}")
    if set(p_nids) != phase_nids_mesh:
        raise ValueError(f"RELEASE-G08 FAIL-CLOSED: NPZ phase_nids ({len(p_nids)}) != mesh phase nodes ({len(phase_nids_mesh)})")
    arr = np.asarray(z[field_key], dtype=np.float64)
    if len(arr) != len(p_nids):
        raise ValueError(f"Field {field_key} length mismatch vs phase_nids in {npz_path}")
    d_map = {n: float(v) for n, v in zip(p_nids, arr)}
    return plot_damage_polygons(nodes, elems, d_map, out_png, title, dpi=dpi, mesh_overlay=mesh_overlay, zoom=zoom)
'''

    comp_py = r'''#!/usr/bin/env python3
"""generate_comparison_plots.py: Cost comparison & element-count evolution plots."""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def plot_cost_bar(cost_json, out_png, title, dpi=180):
    wt = cost_json.get("metrics", {}).get("wall_time_s", {})
    labels, vals = [], []
    for k, v in wt.items():
        if isinstance(v, (int, float)) and "speedup" not in k and "pct" not in k and "failed" not in k:
            labels.append(k.replace("_", " "))
            vals.append(float(v))
    if not vals:
        return None
    fig, ax = plt.subplots(figsize=(7.4, 4.3), dpi=dpi)
    bars = ax.bar(range(len(vals)), vals, color=["#1f4e79", "#d95f02", "#1b9e77", "#7570b3"][:len(vals)])
    ax.set_xticks(range(len(vals)))
    ax.set_xticklabels(labels, rotation=14, ha="right", fontsize=8.5)
    ax.set_ylabel("Walltime (s)")
    ax.set_title(title)
    ax.grid(True, axis="y", alpha=0.3)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2.0, v * 1.01, f"{v:.1f}s", ha="center", va="bottom", fontsize=8.5)
    plt.tight_layout()
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    fig.savefig(out_png, dpi=dpi)
    plt.close(fig)
    return out_png


def plot_element_count_evolution(cycle_stats, out_png, title, dpi=180):
    if len(cycle_stats) < 2:
        return None
    cycs = [int(c["cycle"]) for c in cycle_stats]
    nels = [int(c["n_elems"]) for c in cycle_stats]
    fig, ax = plt.subplots(figsize=(6.8, 4.1), dpi=dpi)
    ax.plot(cycs, nels, marker="o", color="#1f4e79", lw=2.0)
    ax.set_xlabel("Adaptive Remeshing Cycle")
    ax.set_ylabel("Physical Element Count")
    ax.set_title(title)
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    fig.savefig(out_png, dpi=dpi)
    plt.close(fig)
    return out_png
'''

    energy_py = r'''#!/usr/bin/env python3
"""
generate_energy_balance.py (RELEASE-G09)
========================================
Chronological energy accounting:
  - Uses W_ext vs (E_total - E_initial) (handles nonzero E_initial accurately!)
  - Reports signed incremental residual r_i = dW_ext_i - dE_total_i,
    cumulative signed sum(r_i), accumulated absolute sum(|r_i|), and normalized residual
  - Explicitly distinguishes ENERGY_BALANCE_AUDIT (when W_ext present) from
    ENERGY_DECOMPOSITION_ONLY (when W_ext absent in historical CSV).
"""
import json
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def plot_energy_csv(energy_rows, out_png, title, dpi=180, normalize=False):
    if not energy_rows:
        return None, {"classification": "UNAVAILABLE"}
    keys = set(energy_rows[0].keys())
    idx = np.arange(1, len(energy_rows) + 1)
    fig, axes = plt.subplots(1, 2, figsize=(12.0, 4.5), dpi=dpi)
    summary = {"n_increments": len(energy_rows)}

    if {"dw_ext_signed_kNmm", "de_total_kNmm", "cum_signed_gap_kNmm"}.issubset(keys):
        dw = np.array([float(r["dw_ext_signed_kNmm"]) for r in energy_rows])
        de = np.array([float(r["de_total_kNmm"]) for r in energy_rows])
        w_cum = np.cumsum(dw)
        de_cum = np.cumsum(de)
        r_inc = dw - de
        r_cum_signed = np.cumsum(r_inc)
        r_cum_abs = np.cumsum(np.abs(r_inc))
        w_abs_tot = float(np.sum(np.abs(dw)))
        scale = max(float(np.max(np.abs(w_cum))), 1e-15) if normalize else 1.0
        axes[0].plot(idx, w_cum / scale, color="#222222", ls="--", lw=1.8, label="Cum. Signed W_ext")
        axes[0].plot(idx, de_cum / scale, color="#1f4e79", lw=1.9, label="Cum. (E_total - E_initial)")
        axes[1].plot(idx, r_cum_signed, color="#e7298a", lw=1.8, label="Cum. Signed sum(r_i)")
        axes[1].plot(idx, r_cum_abs, color="#d95f02", ls=":", lw=1.6, label="Cum. Abs sum(|r_i|)")
        axes[1].set_ylabel("Energy Balance Residual (kNmm)")
        summary.update({
            "classification": "ENERGY_BALANCE_AUDIT",
            "cum_signed_w_ext_kNmm": float(w_cum[-1]),
            "cum_abs_w_ext_kNmm": w_abs_tot,
            "cum_delta_e_total_kNmm": float(de_cum[-1]),
            "cum_signed_residual_kNmm": float(r_cum_signed[-1]),
            "cum_abs_residual_kNmm": float(r_cum_abs[-1]),
            "normalized_abs_residual_pct": float(100.0 * r_cum_abs[-1] / w_abs_tot) if w_abs_tot > 0 else 0.0,
        })
    elif {"E_elastic_kNmm", "E_fracture_kNmm", "E_total_kNmm"}.issubset(keys) or {"e_elas_kNmm", "e_frac_kNmm", "e_total_kNmm"}.issubset(keys):
        ek = "e_elas_kNmm" if "e_elas_kNmm" in keys else "E_elastic_kNmm"
        fk = "e_frac_kNmm" if "e_frac_kNmm" in keys else "E_fracture_kNmm"
        tk = "e_total_kNmm" if "e_total_kNmm" in keys else "E_total_kNmm"
        ee = np.array([float(r[ek]) for r in energy_rows])
        ef = np.array([float(r[fk]) for r in energy_rows])
        et = np.array([float(r[tk]) for r in energy_rows])
        e0 = float(et[0])
        scale = max(float(np.max(et)), 1e-15) if normalize else 1.0
        axes[0].plot(idx, et / scale, color="#1f4e79", lw=2.0, label="E_total = E_el + E_frac")
        axes[0].plot(idx, ee / scale, color="#3182bd", lw=1.6, label="E_elastic")
        axes[0].plot(idx, ef / scale, color="#d95f02", lw=1.6, label="E_fracture")
        if "w_ext_cum_kNmm" in keys:
            wc = np.array([float(r["w_ext_cum_kNmm"]) for r in energy_rows])
            de_from_init = et - e0
            axes[0].plot(idx, (wc + e0) / scale, color="#222222", ls="--", lw=1.6, label="E_initial + W_ext")
            r_cum = wc - de_from_init
            axes[1].plot(idx, r_cum, color="#e7298a", lw=1.7, label="W_ext - (E_total - E_initial)")
            axes[1].set_ylabel("Signed Residual (kNmm)")
            summary["classification"] = "ENERGY_BALANCE_AUDIT"
        else:
            axes[1].plot(idx, ef, color="#d95f02", lw=1.7, label="E_fracture (W_ext absent: decomposition only)")
            axes[1].set_ylabel("Fracture Energy (kNmm)")
            summary["classification"] = "ENERGY_DECOMPOSITION_ONLY_NO_WEXT_IN_CSV"
        summary.update({"e_initial_kNmm": e0, "e_terminal_total_kNmm": float(et[-1]), "e_terminal_frac_kNmm": float(ef[-1])})
    else:
        plt.close(fig)
        return None, {"classification": "UNRECOGNIZED_CSV_SCHEMA"}

    for ax in axes:
        ax.set_xlabel("Chronological Accepted Increment")
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=8.2)
    axes[0].set_ylabel("Normalized Energy" if normalize else "Energy / Work (kNmm)")
    axes[0].set_title(f"{title} — {summary['classification']}")
    axes[1].set_title(f"{title} — Residual / Dissipation")
    plt.tight_layout()
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    fig.savefig(out_png, dpi=dpi)
    plt.close(fig)
    return out_png, summary
'''

    anim_py = r'''#!/usr/bin/env python3
"""generate_animation.py (RELEASE-G11): Chronologically ordered frame-list -> portable H.264 MP4."""
import os
import shutil
import subprocess


def build_animation_from_ordered_frames(ordered_png_paths, out_mp4, fps=4):
    if fps <= 0:
        raise ValueError(f"FPS must be positive, got {fps}")
    if not ordered_png_paths:
        raise ValueError("Empty ordered frame list")
    for p in ordered_png_paths:
        if not os.path.isfile(p):
            raise FileNotFoundError(f"Missing animation frame: {p}")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found on PATH; install ffmpeg to encode MP4 animations")
    os.makedirs(os.path.dirname(out_mp4), exist_ok=True)
    list_file = out_mp4 + ".concat.txt"
    dur = 1.0 / float(fps)
    with open(list_file, "w", encoding="utf-8") as fh:
        for fr in ordered_png_paths:
            esc = os.path.abspath(fr).replace("\\", "/").replace("'", "'\\''")
            fh.write(f"file '{esc}'\nduration {dur:.6f}\n")
        # Duplicate final frame for ffmpeg concat demuxer compatibility
        last_esc = os.path.abspath(ordered_png_paths[-1]).replace("\\", "/").replace("'", "'\\''")
        fh.write(f"file '{last_esc}'\n")
    # Ensure even pixel dimensions for yuv420p compatibility
    cmd = [
        ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", list_file,
        "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        out_mp4,
    ]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if os.path.isfile(list_file):
        os.remove(list_file)
    if p.returncode != 0 or not os.path.isfile(out_mp4) or os.path.getsize(out_mp4) == 0:
        raise RuntimeError(f"ffmpeg failed (rc={p.returncode}): {p.stderr[-400:]}")
    return out_mp4
'''

    all_vis_py = r'''#!/usr/bin/env python3
"""
generate_all_visualizations.py (Closes RELEASE-G07, G08, G09, G11, G12)
======================================================================
Chronological frame-manifest-driven visualization & MP4 generator for
Case_1, Case_2, Case_3, and Case_4 (Seven Holes).
Returns explicit status: COMPLETE | PARTIAL_REFERENCE_AVAILABILITY | FAILED.
"""
import argparse
import json
import os
import sys

VIS_DIR = os.path.dirname(os.path.abspath(__file__))
REL_ROOT = os.path.abspath(os.path.join(VIS_DIR, ".."))
if VIS_DIR not in sys.path:
    sys.path.insert(0, VIS_DIR)

from extract_results import load_case_reference_bundle
from generate_animation import build_animation_from_ordered_frames
from generate_comparison_plots import plot_cost_bar, plot_element_count_evolution
from generate_damage_contours import plot_damage_from_npz, plot_damage_polygons
from generate_energy_balance import plot_energy_csv
from generate_mesh_images import load_cycle_json_mesh_and_damage, plot_mesh_h_over_l0, plot_mesh_polygons

CASE_MAP = {
    "Case_1": ("reference_results/Case_1", "config/case1_mode1.json"),
    "Case_2": ("reference_results/Case_2", "config/case2_off_axis_hole.json"),
    "Case_3": ("reference_results/Case_3", "config/case3_notch_holes.json"),
    "Case_4": ("reference_results/Case_4_Seven_Holes", "config/case4_seven_holes.json"),
}


def run_for_case(case_id, source, results_dir, output_dir, dpi, fps, normalize_energy, mesh_overlay, skip_video):
    ref_rel, cfg_rel = CASE_MAP[case_id]
    cfg = json.load(open(os.path.join(REL_ROOT, cfg_rel), "r", encoding="utf-8"))
    src_dir = os.path.join(REL_ROOT, ref_rel) if source == "reference" else os.path.abspath(results_dir)
    if not os.path.isdir(src_dir):
        raise FileNotFoundError(f"Results directory not found for {case_id}: {src_dir}")
    out_case = os.path.join(os.path.abspath(output_dir), case_id)
    os.makedirs(out_case, exist_ok=True)

    l0 = float(cfg["material"]["l0_mm"])
    bundle = load_case_reference_bundle(src_dir)
    generated = []
    videos = []
    energy_audits = []
    missing = list(bundle["missing"])

    # 1. Cost chart
    if bundle["cost"]:
        p = plot_cost_bar(bundle["cost"], os.path.join(out_case, f"{case_id}_computational_cost.png"), f"{case_id}: Computational Cost Comparison", dpi=dpi)
        if p:
            generated.append(p)
    else:
        missing.append("computational_cost JSON missing")

    # 2. Energy balance charts (every packaged energy CSV)
    for ef in bundle["energy_files"]:
        stem = os.path.splitext(ef["file"])[0]
        p, esum = plot_energy_csv(ef["rows"], os.path.join(out_case, f"{case_id}_energy_{stem}.png"), f"{case_id}: {stem}", dpi=dpi, normalize=normalize_energy)
        if p:
            generated.append(p)
        energy_audits.append({"file": ef["file"], **esum})

    # 3. Chronological frame-manifest rendering (ordered strictly by integer cycle, step, increment!)
    fm = bundle["frame_manifest"]
    if fm and fm.get("frames"):
        frames = sorted(fm["frames"], key=lambda r: (int(r.get("cycle", 0)), int(r.get("step", 0)), int(r.get("increment", 0))))
        mesh_frames, dmg_frames, cyc_stats = [], [], []
        for fr in frames:
            kind = fr["kind"]
            cid_lbl = f"cycle_{int(fr['cycle']):03d}_inc_{int(fr.get('increment', 0)):04d}"
            if kind == "cycle_json":
                jp = os.path.join(src_dir, fr["path"])
                nodes, elems, d_map, obj = load_cycle_json_mesh_and_damage(jp)
                cyc_stats.append({"cycle": int(fr["cycle"]), "n_elems": len(elems)})
                pm = plot_mesh_polygons(nodes, elems, l0, os.path.join(out_case, "mesh_frames", f"{case_id}_mesh_{cid_lbl}.png"),
                                        f"{case_id} Cycle {fr['cycle']} Mesh", dpi=dpi)
                pd = plot_damage_polygons(nodes, elems, d_map, os.path.join(out_case, "damage_frames", f"{case_id}_damage_{cid_lbl}.png"),
                                          f"{case_id} Cycle {fr['cycle']} Damage", dpi=dpi, mesh_overlay=mesh_overlay)
                mesh_frames.append(pm); dmg_frames.append(pd)
                generated.extend([pm, pd])
            elif kind == "inp_npz_state":
                ip = os.path.join(src_dir, fr["inp_path"])
                npzp = os.path.join(src_dir, fr["npz_path"])
                fk = fr["field_key"]
                pm = plot_mesh_h_over_l0(ip, l0, os.path.join(out_case, "mesh_frames", f"{case_id}_mesh_{cid_lbl}_{fk}.png"),
                                         f"{case_id} {fr.get('label', fk)} Mesh", dpi=dpi)
                pd = plot_damage_from_npz(ip, npzp, fk, os.path.join(out_case, "damage_frames", f"{case_id}_damage_{cid_lbl}_{fk}.png"),
                                          f"{case_id} {fr.get('label', fk)}", dpi=dpi, mesh_overlay=mesh_overlay)
                mesh_frames.append(pm); dmg_frames.append(pd)
                generated.extend([pm, pd])
            elif kind == "historical_png_frame":
                hp = os.path.join(src_dir, fr["path"])
                if os.path.isfile(hp):
                    dmg_frames.append(hp)
        if cyc_stats:
            pe = plot_element_count_evolution(cyc_stats, os.path.join(out_case, f"{case_id}_element_count_evolution.png"), f"{case_id}: Adaptive Element Count Evolution", dpi=dpi)
            if pe:
                generated.append(pe)
        if not skip_video:
            if len(mesh_frames) >= 2:
                vm = build_animation_from_ordered_frames(mesh_frames, os.path.join(out_case, f"{case_id}_adaptive_mesh_evolution.mp4"), fps=fps)
                videos.append(vm)
            if len(dmg_frames) >= 2:
                vd = build_animation_from_ordered_frames(dmg_frames, os.path.join(out_case, f"{case_id}_phase_field_damage_evolution.mp4"), fps=fps)
                videos.append(vd)
    else:
        missing.append("No chronological frame_manifest frames available")

    case_status = "COMPLETE" if not missing else "PARTIAL_REFERENCE_AVAILABILITY"
    summary = {
        "case_id": case_id,
        "status": case_status,
        "source": src_dir,
        "generated_png_count": len(generated),
        "generated_videos": videos,
        "energy_audits": energy_audits,
        "missing_or_limitations": missing,
    }
    with open(os.path.join(out_case, "visualization_manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)
    return summary


def main():
    ap = argparse.ArgumentParser(description="Automated chronological visualization & MP4 generator for Adaptive_Remeshing_PFF")
    ap.add_argument("--benchmark", required=True, choices=["Case_1", "Case_2", "Case_3", "Case_4", "all"])
    ap.add_argument("--source", default="reference", choices=["reference", "workdir"])
    ap.add_argument("--results-dir", default=None)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--dpi", type=int, default=160)
    ap.add_argument("--fps", type=int, default=2)
    ap.add_argument("--normalize-energy", action="store_true")
    ap.add_argument("--no-mesh-overlay", action="store_true")
    ap.add_argument("--skip-video", action="store_true")
    ap.add_argument("--strict-complete", action="store_true", help="Exit non-zero if any benchmark reports PARTIAL_REFERENCE_AVAILABILITY")
    args = ap.parse_args()

    targets = ["Case_1", "Case_2", "Case_3", "Case_4"] if args.benchmark == "all" else [args.benchmark]
    results = []
    for cid in targets:
        results.append(run_for_case(cid, args.source, args.results_dir, args.output_dir, args.dpi, args.fps, args.normalize_energy, not args.no_mesh_overlay, args.skip_video))
    overall = "COMPLETE" if all(r["status"] == "COMPLETE" for r in results) else "PARTIAL_REFERENCE_AVAILABILITY"
    print(json.dumps({"overall_status": overall, "benchmarks_processed": len(results), "results": results}, indent=2))
    if args.strict_complete and overall != "COMPLETE":
        return 10
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''

    for name, src in [
        ("visualization/extract_results.py", extract_py),
        ("visualization/generate_mesh_images.py", mesh_img_py),
        ("visualization/generate_damage_contours.py", damage_py),
        ("visualization/generate_comparison_plots.py", comp_py),
        ("visualization/generate_energy_balance.py", energy_py),
        ("visualization/generate_animation.py", anim_py),
        ("visualization/generate_all_visualizations.py", all_vis_py),
    ]:
        write_text(name, src, manifest_entries, "visualization_pipeline_v2")


def build_hardened_runner(manifest_entries):
    """Closes RELEASE-G04: Explicit --cpus, --uel, --abaqus-cmd propagation; fail-closed diagnostics."""
    runner = r'''#!/usr/bin/env python3
"""
run_benchmark.py (v2 — Closes RELEASE-G04)
==========================================
Portable benchmark runner for Case_1, Case_2, Case_3 (historical + improved), and Case_4 (Seven Holes).
Explicitly propagates --cpus, --uel, --abaqus-cmd, and --workdir; never silently overrides CPU count
or returns fake success when Abaqus or required inputs are absent.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
CFG_MAP = {
    "Case_1": "config/case1_mode1.json",
    "Case_2": "config/case2_off_axis_hole.json",
    "Case_3": "config/case3_notch_holes.json",
    "Case_4": "config/case4_seven_holes.json",
}


def check_env(abaqus_cmd):
    sys.path.insert(0, os.path.join(ROOT, "src"))
    import portable_state_transfer as pst
    report = {
        "python": sys.version.split()[0],
        "standalone_core": pst.verify_standalone_imports(),
        "packages": {},
        "abaqus": shutil.which(abaqus_cmd),
        "ifort": shutil.which("ifort"),
        "ffmpeg": shutil.which("ffmpeg"),
    }
    for pkg in ("numpy", "scipy", "matplotlib"):
        try:
            m = __import__(pkg)
            report["packages"][pkg] = getattr(m, "__version__", "installed")
        except ImportError:
            report["packages"][pkg] = "MISSING"
    print(json.dumps(report, indent=2))
    return 0 if all(v != "MISSING" for v in report["packages"].values()) else 2


def verify_offline(benchmark, out_dir, dpi, fps, strict_complete):
    vis_script = os.path.join(ROOT, "visualization", "generate_all_visualizations.py")
    cmd = [sys.executable, vis_script, "--benchmark", benchmark, "--source", "reference", "--output-dir", out_dir, "--dpi", str(dpi), "--fps", str(fps)]
    if strict_complete:
        cmd.append("--strict-complete")
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.stdout:
        print(p.stdout)
    if p.returncode != 0:
        if p.stderr:
            sys.stderr.write(p.stderr)
        return p.returncode
    return 0


def run_solver_mode(benchmark, implementation, mode, workdir, cpus, abaqus_cmd, uel_override):
    if cpus < 1:
        sys.stderr.write("ERROR: --cpus must be >= 1\n")
        return 2
    cfg = json.load(open(os.path.join(ROOT, CFG_MAP[benchmark]), "r", encoding="utf-8"))
    abq = shutil.which(abaqus_cmd)
    if not abq:
        sys.stderr.write(f"ERROR: Abaqus executable '{abaqus_cmd}' not found on PATH. Cannot run {benchmark} ({mode}/{implementation}). Use --mode verify-offline for Abaqus-free verification.\n")
        return 3

    impl_key = "conventional" if mode == "conventional" else implementation
    impl_cfg = cfg["implementations"].get(impl_key)
    if not impl_cfg:
        sys.stderr.write(f"ERROR: Implementation '{impl_key}' is not configured for {benchmark}.\n")
        return 4

    uel_rel = uel_override or impl_cfg.get("uel") or impl_cfg.get("uel_virgin")
    if not uel_rel:
        sys.stderr.write(f"ERROR: No UEL configured for {benchmark} ({impl_key}).\n")
        return 5
    uel_abs = uel_rel if os.path.isabs(uel_rel) else os.path.join(ROOT, uel_rel)
    if not os.path.isfile(uel_abs):
        sys.stderr.write(f"ERROR: Configured UEL file missing: {uel_abs}\n")
        return 5

    inp_rel = impl_cfg.get("initial_inp") or impl_cfg.get("inp")
    if not inp_rel or not os.path.isfile(os.path.join(ROOT, inp_rel)):
        sys.stderr.write(f"ERROR: Input deck missing for {benchmark} ({impl_key}): {inp_rel}\n")
        return 6

    os.makedirs(workdir, exist_ok=True)
    job_name = f"{benchmark}_{impl_key}_{mode}"
    dst_inp = os.path.join(workdir, job_name + ".inp")
    dst_uel = os.path.join(workdir, os.path.basename(uel_abs))
    shutil.copy2(os.path.join(ROOT, inp_rel), dst_inp)
    shutil.copy2(uel_abs, dst_uel)
    cmd = [abq, f"job={job_name}", f"user={os.path.basename(dst_uel)}", f"cpus={cpus}", "interactive"]
    print(f"[RUN] Executing portable solver command in {workdir}: {' '.join(cmd)}")
    return subprocess.run(cmd, cwd=workdir).returncode


def main():
    ap = argparse.ArgumentParser(description="Adaptive_Remeshing_PFF Portable Benchmark Runner (v2)")
    ap.add_argument("--check-env", action="store_true")
    ap.add_argument("--benchmark", choices=["Case_1", "Case_2", "Case_3", "Case_4", "all"], default="all")
    ap.add_argument("--implementation", choices=["historical", "improved"], default="historical")
    ap.add_argument("--mode", choices=["verify-offline", "conventional", "adaptive"], default="verify-offline")
    ap.add_argument("--workdir", default="./work_output")
    ap.add_argument("--cpus", type=int, default=1)
    ap.add_argument("--abaqus-cmd", default="abaqus")
    ap.add_argument("--uel", default=None, help="Optional explicit UEL Fortran source path override")
    ap.add_argument("--dpi", type=int, default=150)
    ap.add_argument("--fps", type=int, default=2)
    ap.add_argument("--strict-complete", action="store_true")
    args = ap.parse_args()

    if args.check_env:
        return check_env(args.abaqus_cmd)
    if args.mode == "verify-offline":
        return verify_offline(args.benchmark, args.workdir, args.dpi, args.fps, args.strict_complete)
    if args.benchmark == "all":
        sys.stderr.write("ERROR: Specify a single benchmark (Case_1..Case_4) for solver execution.\n")
        return 2
    return run_solver_mode(args.benchmark, args.implementation, args.mode, args.workdir, args.cpus, args.abaqus_cmd, args.uel)


if __name__ == "__main__":
    sys.exit(main())
'''
    write_text("run_benchmark.py", runner, manifest_entries, "cli_runner_v2")


def main():
    manifest_entries = []
    missing_list = []
    rev = git_head_sha()

    for cname in ("Case_1", "Case_2", "Case_3", "Case_4_Seven_Holes"):
        for sub in SUBDIRS_14:
            os.makedirs(os.path.join(REL_ROOT, "reference_results", cname, sub), exist_ok=True)
    for bsub in (
        "benchmarks/Case_1/original_source",
        "benchmarks/Case_2/original_source",
        "benchmarks/Case_3/historical_successful/original_source",
        "benchmarks/Case_3/improved_incremental",
        "benchmarks/Case_3/conventional",
        "benchmarks/Case_4_Seven_Holes/original_source",
        "benchmarks/conventional_generator",
        "manuals", "tests", "src", "uel", "config", "visualization",
    ):
        os.makedirs(os.path.join(REL_ROOT, bsub), exist_ok=True)

    # Remove old non-portable state_transfer_and_deck.py from src/ (RELEASE-G06!)
    old_nonport = os.path.join(REL_ROOT, "src", "state_transfer_and_deck.py")
    if os.path.isfile(old_nonport):
        os.remove(old_nonport)

    # Versioned UELs
    safe_copy("models/computational_cost_analysis/case1/method_c/f42_mixed_uel.for", "uel/f42_mixed_uel_historical.for", manifest_entries, missing_list, "uel_historical", ["1425070", "1425369", "1425778", "1425064", "1425354"], "historical")
    safe_copy("models/pandey_kumar_mode1/304_method_c_case3_uel_v3_r2/f42_mixed_uel_v3_r2.for", "uel/f42_mixed_uel_v3_r2_constrained.for", manifest_entries, missing_list, "uel_constrained_pkg304", ["N1_imfd026", "1426933", "1426939"], "improved_pkg304")
    safe_copy("models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/src/f42_mixed_uel_v3_r2_incr_u.for", "uel/f42_mixed_uel_v3_r2_incr_u.for", manifest_entries, missing_list, "uel_incr_u_r6", ["1426912", "1426917"], "improved_r6_incr_u")

    # Portable core & conventional deck generator
    build_portable_core(manifest_entries, missing_list)
    safe_copy("models/computational_cost_analysis/generate_normal_decks.py", "benchmarks/conventional_generator/generate_normal_decks.py", manifest_entries, missing_list, "conventional_deck_generator", ["1425354", "1425704", "1425066", "1425705"], "conventional")

    # Benchmark sources, inputs, historical energy CSVs, cost data, summaries & animations
    copies = [
        # Case 1
        ("models/computational_cost_analysis/case1/method_c/case1_single_job_orchestrator.py", "benchmarks/Case_1/original_source/case1_single_job_orchestrator.py", "case1_orchestrator", ["1425354"], "historical"),
        ("models/computational_cost_analysis/case1/method_c/generate_case1_adaptive_corridor_mesh.py", "benchmarks/Case_1/original_source/generate_case1_adaptive_corridor_mesh.py", "case1_mesh_gen", ["1425354"], "historical"),
        ("models/computational_cost_analysis/case1/method_c/PK_METHOD_C_CASE1_COARSE_JOB1.inp", "benchmarks/Case_1/PK_METHOD_C_CASE1_COARSE_JOB1.inp", "case1_initial_inp", ["1425354"], "historical"),
        ("models/computational_cost_analysis/case1/method_c/PK_METHOD_C_CASE1_COARSE_JOB1.inp", "reference_results/Case_1/initial_mesh/PK_METHOD_C_CASE1_COARSE_JOB1.inp", "case1_ref_mesh", ["1425354"], "historical"),
        ("models/computational_cost_analysis/case1/case1_cost_comparison.json", "reference_results/Case_1/computational_cost/case1_cost_comparison.json", "case1_cost", ["1425354"], "historical"),
        ("models/computational_cost_analysis/case1/case1_cost_comparison.csv", "reference_results/Case_1/computational_cost/case1_cost_comparison.csv", "case1_cost_csv", ["1425354"], "historical"),
        ("models/computational_cost_analysis/case1/method_c/METHOD_C_CASE1_FULL_RUN_SUMMARY.json", "reference_results/Case_1/validation/METHOD_C_CASE1_FULL_RUN_SUMMARY.json", "case1_summary", ["1425354"], "historical"),
        ("models/computational_cost_analysis/case1/normal/uel_energy_balance.csv", "reference_results/Case_1/energy_balance/case1_normal_uel_energy_balance.csv", "case1_energy", ["1425354"], "conventional"),
        ("results/validation/post_meeting_dec2/cases12_rf_curves.json", "reference_results/Case_1/raw_data/cases12_rf_curves.json", "case1_rf", ["1425354"], "historical"),
        ("docs/meetings/2026-12-02/videos/video_case1_geometry_bc_adaptive_remesh.mp4", "reference_results/Case_1/animations/video_case1_geometry_bc_adaptive_remesh.mp4", "case1_video", ["1425354"], "historical"),

        # Case 2
        ("models/computational_cost_analysis/case2/method_c/case2_single_job_orchestrator.py", "benchmarks/Case_2/original_source/case2_single_job_orchestrator.py", "case2_orchestrator", ["1425064"], "historical"),
        ("models/computational_cost_analysis/case2/method_c/generate_case2_adaptive_corridor_mesh.py", "benchmarks/Case_2/original_source/generate_case2_adaptive_corridor_mesh.py", "case2_mesh_gen", ["1425064"], "historical"),
        ("models/computational_cost_analysis/case2/method_c/PK_METHOD_C_CASE2_COARSE_JOB1.inp", "benchmarks/Case_2/PK_METHOD_C_CASE2_COARSE_JOB1.inp", "case2_initial_inp", ["1425064"], "historical"),
        ("models/pandey_kumar_mode1/292_method_c_case2/PK_METHOD_C_CASE2_ADAPTIVE_PHYS.inp", "benchmarks/Case_2/PK_METHOD_C_CASE2_ADAPTIVE_PHYS.inp", "case2_adapt_phys", ["1425064"], "historical"),
        ("models/computational_cost_analysis/case2/method_c/PK_METHOD_C_CASE2_COARSE_JOB1.inp", "reference_results/Case_2/initial_mesh/PK_METHOD_C_CASE2_COARSE_JOB1.inp", "case2_ref_mesh", ["1425064"], "historical"),
        ("models/computational_cost_analysis/case2/case2_cost_comparison.json", "reference_results/Case_2/computational_cost/case2_cost_comparison.json", "case2_cost", ["1425064", "1425704"], "historical"),
        ("models/computational_cost_analysis/case2/case2_cost_comparison.csv", "reference_results/Case_2/computational_cost/case2_cost_comparison.csv", "case2_cost_csv", ["1425064", "1425704"], "historical"),
        ("models/computational_cost_analysis/case2/method_c/METHOD_C_CASE2_FULL_RUN_SUMMARY.json", "reference_results/Case_2/validation/METHOD_C_CASE2_FULL_RUN_SUMMARY.json", "case2_summary", ["1425064"], "historical"),
        ("results/validation/post_meeting_dec2/cases12_rf_curves.json", "reference_results/Case_2/raw_data/cases12_rf_curves.json", "case2_rf", ["1425064", "1425704"], "historical"),
        ("docs/meetings/2026-12-02/videos/video_case2_geometry_bc_adaptive_remesh.mp4", "reference_results/Case_2/animations/video_case2_geometry_bc_adaptive_remesh.mp4", "case2_video", ["1425064"], "historical"),

        # Case 3 Historical + Improved + Conventional
        ("models/computational_cost_analysis/case3/method_c/case3_single_job_orchestrator.py", "benchmarks/Case_3/historical_successful/original_source/case3_single_job_orchestrator.py", "case3_hist_orch", ["1425070", "1425369", "1425778"], "historical"),
        ("models/computational_cost_analysis/case3/method_c/generate_case3_adaptive_corridor_mesh.py", "benchmarks/Case_3/historical_successful/original_source/generate_case3_adaptive_corridor_mesh.py", "case3_hist_mesh_gen", ["1425070", "1425369", "1425778"], "historical"),
        ("models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_COARSE_JOB1.inp", "benchmarks/Case_3/historical_successful/PK_METHOD_C_CASE3_COARSE_JOB1.inp", "case3_hist_coarse_inp", ["1425070"], "historical"),
        ("models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_COARSE_PHYS.inp", "benchmarks/Case_3/historical_successful/PK_METHOD_C_CASE3_COARSE_PHYS.inp", "case3_hist_coarse_phys", ["1425070"], "historical"),
        ("models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_ADAPTIVE_PHYS.inp", "benchmarks/Case_3/historical_successful/PK_METHOD_C_CASE3_ADAPTIVE_PHYS.inp", "case3_hist_adapt_phys", ["1425070"], "historical"),
        ("models/pandey_kumar_mode1/290_method_c_case3_rerun/METHOD_C_CASE3_RERUN_SUMMARY.json", "reference_results/Case_3/validation/METHOD_C_CASE3_HISTORICAL_RERUN_SUMMARY.json", "case3_hist_summary", ["1425070"], "historical"),
        ("models/pandey_kumar_mode1/290_method_c_case3_rerun/case3_full_progression_manifest.json", "reference_results/Case_3/raw_data/case3_full_progression_manifest.json", "case3_hist_progression_manifest", ["1425070"], "historical"),
        ("models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_uel_energy_balance.csv", "reference_results/Case_3/energy_balance/case3_hist_cycle1_uel_energy_balance.csv", "case3_hist_c1_energy", ["1425070"], "historical"),
        ("models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE2_REFINED_JOB3_uel_energy_balance.csv", "reference_results/Case_3/energy_balance/case3_hist_cycle2_uel_energy_balance.csv", "case3_hist_c2_energy", ["1425070"], "historical"),
        ("models/computational_cost_analysis/case3/case3_cost_comparison.json", "reference_results/Case_3/computational_cost/case3_cost_comparison.json", "case3_cost", ["1425066", "1425070"], "historical"),
        ("models/computational_cost_analysis/case3/case3_cost_comparison.csv", "reference_results/Case_3/computational_cost/case3_cost_comparison.csv", "case3_cost_csv", ["1425066", "1425070"], "historical"),
        ("results/validation/post_meeting_dec2/case3_sensitivity_w15_metrics.json", "reference_results/Case_3/validation/case3_historical_w15_metrics.json", "case3_hist_w15", ["1425369", "1425778"], "historical"),
        ("results/validation/evidence_stage_n1_imfd026_r1/PK_C3_STAGE_N1_C0_CONSTR.inp", "reference_results/Case_3/initial_mesh/PK_C3_STAGE_N1_C0_CONSTR.inp", "case3_impr_n1_inp", ["N1_imfd026"], "improved_pkg304"),
        ("models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n0_resolved_donor/PK_C3_N0_RES_DONOR.inp", "benchmarks/Case_3/improved_incremental/PK_C3_N0_RES_DONOR.inp", "case3_impr_n0_res_inp", ["1426933", "1426939"], "improved_pkg304"),
        ("results/validation/evidence_stage_n2_1426917_ctrl_a_solve/ctrl_a_1426917_scientific_audit.json", "reference_results/Case_3/validation/ctrl_a_1426917_scientific_audit.json", "case3_impr_1426917_audit", ["1426917"], "improved_r6_incr_u"),
        ("results/validation/evidence_stage_n2_1426917_ctrl_a_solve/ctrl_a_1426917_chronological_curve.csv", "reference_results/Case_3/energy_balance/ctrl_a_1426917_chronological_curve.csv", "case3_impr_1426917_energy", ["1426917"], "improved_r6_incr_u"),
        ("results/validation/evidence_stage_n2_1426917_ctrl_a_solve/ctrl_a_1426917_hold_and_terminal_fields.npz", "reference_results/Case_3/raw_data/ctrl_a_1426917_hold_and_terminal_fields.npz", "case3_impr_1426917_fields", ["1426917"], "improved_r6_incr_u"),
        ("docs/meetings/2026-12-02/videos/video_case3_adaptive_vs_narrow_normal_odb_comparison.mp4", "reference_results/Case_3/animations/video_case3_adaptive_vs_narrow_normal_odb_comparison.mp4", "case3_hist_video_comp", ["1425070", "1425269"], "historical"),

        # Case 4 Seven Holes (Internal Case 5)
        ("models/computational_cost_analysis/case5/method_c/case5_single_job_orchestrator.py", "benchmarks/Case_4_Seven_Holes/original_source/case5_single_job_orchestrator.py", "case4_7h_orch", ["1425705"], "historical"),
        ("models/computational_cost_analysis/case5/method_c/generate_case5_adaptive_corridor_mesh.py", "benchmarks/Case_4_Seven_Holes/original_source/generate_case5_adaptive_corridor_mesh.py", "case4_7h_mesh_gen", ["1425705"], "historical"),
        ("models/computational_cost_analysis/case5/method_c/PK_METHOD_C_CASE5_COARSE_JOB1.inp", "benchmarks/Case_4_Seven_Holes/PK_METHOD_C_CASE5_COARSE_JOB1.inp", "case4_7h_initial_inp", ["1425705"], "historical"),
        ("models/pandey_kumar_mode1/293_method_c_case5/PK_METHOD_C_CASE5_ADAPTIVE_PHYS.inp", "benchmarks/Case_4_Seven_Holes/PK_METHOD_C_CASE5_ADAPTIVE_PHYS.inp", "case4_7h_adapt_phys", ["1425705"], "historical"),
        ("models/computational_cost_analysis/case5/method_c/PK_METHOD_C_CASE5_COARSE_JOB1.inp", "reference_results/Case_4_Seven_Holes/initial_mesh/PK_METHOD_C_CASE5_COARSE_JOB1.inp", "case4_7h_ref_mesh", ["1425705"], "historical"),
        ("models/computational_cost_analysis/case5/case5_cost_comparison.json", "reference_results/Case_4_Seven_Holes/computational_cost/case5_cost_comparison.json", "case4_7h_cost", ["1424423", "1425705"], "historical"),
        ("models/computational_cost_analysis/case5/case5_cost_comparison.csv", "reference_results/Case_4_Seven_Holes/computational_cost/case5_cost_comparison.csv", "case4_7h_cost_csv", ["1424423", "1425705"], "historical"),
        ("results/validation/normal_baseline_resolution/case5_normal_riks_validation.json", "reference_results/Case_4_Seven_Holes/validation/case5_normal_riks_validation.json", "case4_7h_val", ["1425705"], "conventional"),
        ("results/validation/normal_baseline_resolution/case5_riks_vs_method_c_bundle.json", "reference_results/Case_4_Seven_Holes/raw_data/case5_riks_vs_method_c_bundle.json", "case4_7h_rf", ["1425705"], "historical"),
        ("docs/meetings/2026-12-02/videos/video_case5_geometry_bc_adaptive_remesh.mp4", "reference_results/Case_4_Seven_Holes/animations/video_case5_geometry_bc_adaptive_remesh.mp4", "case4_7h_video", ["1425705"], "historical"),
    ]
    for src_rel, dst_rel, role, jids, iv in copies:
        safe_copy(src_rel, dst_rel, manifest_entries, missing_list, role, jids, iv)

    # Copy ALL 22 authentic extracted cycle mesh+damage JSONs + build chronological frame_manifest.json for every case!
    c1_frames = []
    for k in range(6):
        fn = f"case1_cycle{k}.json"
        safe_copy(f"docs/meetings/2026-12-02/extracted_data/{fn}", f"reference_results/Case_1/raw_data/{fn}", manifest_entries, missing_list, f"case1_cycle{k}_field", ["1425354"], "historical")
        c1_frames.append({"cycle": k, "step": 1, "increment": k, "kind": "cycle_json", "path": f"raw_data/{fn}"})
    write_text("reference_results/Case_1/raw_data/frame_manifest.json", json.dumps({"case_id": "Case_1", "frames": c1_frames}, indent=2) + "\n", manifest_entries, "frame_manifest")

    c2_frames = []
    for k in range(5):
        fn = f"case2_cycle{k}.json"
        safe_copy(f"docs/meetings/2026-12-02/extracted_data/{fn}", f"reference_results/Case_2/raw_data/{fn}", manifest_entries, missing_list, f"case2_cycle{k}_field", ["1425064"], "historical")
        c2_frames.append({"cycle": k, "step": 1, "increment": k, "kind": "cycle_json", "path": f"raw_data/{fn}"})
    write_text("reference_results/Case_2/raw_data/frame_manifest.json", json.dumps({"case_id": "Case_2", "frames": c2_frames}, indent=2) + "\n", manifest_entries, "frame_manifest")

    c3_frames = [
        {"cycle": 0, "step": 1, "increment": 1, "kind": "inp_npz_state", "inp_path": "initial_mesh/PK_C3_STAGE_N1_C0_CONSTR.inp", "npz_path": "raw_data/ctrl_a_1426917_hold_and_terminal_fields.npz", "field_key": "d_hold", "label": "Control-A Step-1 Hold (u2=0.05754 mm)"},
        {"cycle": 0, "step": 2, "increment": 300, "kind": "inp_npz_state", "inp_path": "initial_mesh/PK_C3_STAGE_N1_C0_CONSTR.inp", "npz_path": "raw_data/ctrl_a_1426917_hold_and_terminal_fields.npz", "field_key": "d_term", "label": "Control-A Step-2 Inc 300 (u2=0.06066 mm)"},
    ]
    write_text("reference_results/Case_3/raw_data/frame_manifest.json", json.dumps({"case_id": "Case_3", "frames": c3_frames}, indent=2) + "\n", manifest_entries, "frame_manifest")

    c4_frames = []
    for k in range(11):
        fn = f"case5_cycle{k}.json"
        safe_copy(f"docs/meetings/2026-12-02/extracted_data/{fn}", f"reference_results/Case_4_Seven_Holes/raw_data/{fn}", manifest_entries, missing_list, f"case4_7h_cycle{k}_field", ["1425705"], "historical")
        c4_frames.append({"cycle": k, "step": 1, "increment": k, "kind": "cycle_json", "path": f"raw_data/{fn}"})
    write_text("reference_results/Case_4_Seven_Holes/raw_data/frame_manifest.json", json.dumps({"case_id": "Case_4", "internal_repo_id": "Case_5", "frames": c4_frames}, indent=2) + "\n", manifest_entries, "frame_manifest")

    build_verified_configs(manifest_entries)
    build_hardened_visualization_suite(manifest_entries)
    build_hardened_runner(manifest_entries)

    # Updated KNOWN_LIMITATIONS.md & CHANGELOG.md
    known_lim = """# Known Limitations & Transparent Scientific Boundaries

1. **Historical vs Improved Case 3 Separation:** The preserved historical Case 3 campaigns (`1425070` 54-cycle narrow-band; `1425369`/`1425778` 60-cycle expanded-band) achieved full specimen severance under the historical staggered UEL (`CE8D5EDC...`) but predate the strict coupled PDAS residual, common-point irreversibility, and `<= 5.0%` fixed-load Hold continuity gates introduced later. The improved constrained/incremental variant (`DF936C9F...` / `244B5A2C...`) verified machine-precision same-mesh Hold identity (`+8.503e-14%`) and `+0.9430 mm` RIKS propagation in job `1426917.mmaster02`, while non-matching resolved-donor cycles (`N0_RES -> N1_RES -> N2_RES`) are actively under live HPC validation (`1426939.mmaster02`).
2. **Energy Accounting (`CASE3-ENERGY-01` OPEN):** `Case_1` historical normal CSV provides stored elastic/fracture energy decomposition without external work `W_ext`; `Case_2` and `Case_4` (internal `Case_5`) historical archives did not retain `uel_energy_balance.csv` locally (explicitly labeled missing rather than fabricated); `Case_3` Control-A (`1426917`) exhibits a systematic positive signed Advance discrepancy (`+0.0002537 kNmm`, `1.90%` of absolute work) under active investigation.
3. **Conventional Full-Area Large Input Decks:** The 65–70 MB conventional reference `.inp` decks for `Case_3` (`1425066`, `l0=0.15 mm, Gc=0.0027`) and `Case_4` (`1425705`, `155,054` elems) are reproducible via `benchmarks/conventional_generator/generate_normal_decks.py` rather than duplicated inside git.
4. **External Sharing / Licensing:** Official Abaqus + Intel Fortran licensing is required for live solver runs (`--mode adaptive` / `--mode conventional`); offline visualization and verification (`--mode verify-offline`) run completely without Abaqus.
"""
    write_text("KNOWN_LIMITATIONS.md", known_lim, manifest_entries, "documentation")

    explicit_missing = missing_list + [
        {"benchmark": "Case_1", "artifact": "W_ext column in historical normal uel_energy_balance.csv", "status": "ENERGY_DECOMPOSITION_ONLY"},
        {"benchmark": "Case_2", "artifact": "historical uel_energy_balance.csv", "status": "MISSING_IN_HISTORICAL_ARCHIVE"},
        {"benchmark": "Case_4_Seven_Holes (Internal Case_5)", "artifact": "historical uel_energy_balance.csv", "status": "MISSING_IN_HISTORICAL_ARCHIVE"},
        {"benchmark": "Case_3 (historical_successful)", "artifact": "8.8MB full historical video_case3_geometry_bc_adaptive_remesh.mp4", "status": "BUNDLED_AT_FINAL_ZIP_ASSEMBLY"},
    ]

    rel_manifest = {
        "schema": "SUPERVISOR_RELEASE_MANIFEST_V3_HARDENED",
        "package_name": "Adaptive_Remeshing_PFF",
        "classification": "SUPERVISOR_REVIEW_CANDIDATE",
        "source_git_revision": rev,
        "external_sharing_authorized": False,
        "email_authorized": False,
        "pbs_submissions_consumed": 0,
        "closed_release_findings": [
            "RELEASE-G01", "RELEASE-G02", "RELEASE-G03", "RELEASE-G04", "RELEASE-G05",
            "RELEASE-G06", "RELEASE-G07", "RELEASE-G08", "RELEASE-G09", "RELEASE-G10",
            "RELEASE-G11", "RELEASE-G12", "RELEASE-G13",
        ],
        "benchmark_identity_mapping": {
            "Case_1": "Internal Case_1 (1x1 mm edge-cracked plate, l0=0.0075 mm)",
            "Case_2": "Internal Case_2 (1x1 mm plate with off-axis hole at (0.65,0.65) r=0.10 mm, l0=0.0075 mm)",
            "Case_3": "Internal Case_3 (65x120 mm plate with central hole (36.5,51.0) r=10 mm & 2 pin holes r=5 mm; historical_successful + improved_incremental l0=0.285 mm, conventional 1425066 l0=0.150 mm)",
            "Case_4_Seven_Holes": "Internal Case_5 (1x1 mm plate with 3 holes r=0.10 mm + 4 holes r=0.05 mm, executed l0=0.0080 mm; distinct from 5-hole pilot)",
        },
        "packaged_artifact_count": len(manifest_entries),
        "packaged_artifacts": manifest_entries,
        "missing_artifact_checklist": explicit_missing,
    }
    mf_path = os.path.join(REL_ROOT, "RELEASE_MANIFEST.json")
    with open(mf_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(rel_manifest, fh, indent=2)
    print(f"BUILT HARDENED release/Adaptive_Remeshing_PFF: {len(manifest_entries)} artifacts, {len(explicit_missing)} explicit missing items")
    print("RELEASE_MANIFEST_SHA256:", sha256_file(mf_path))


if __name__ == "__main__":
    main()
