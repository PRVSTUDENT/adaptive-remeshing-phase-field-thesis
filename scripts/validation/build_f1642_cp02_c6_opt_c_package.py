#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Offline F1642 (CP02 -> C6 Held-Load, Option C Symmetric Mean at Node 7685,
3-Layer Companion UMATELEM ODB SDV Output) Package Builder & Dry-Run Validator.

Builds the standalone candidate package in a separate test copy at:
    models/pandey_kumar_mode1/295_f1642_c6_cp02_held_load_opt_c_r1/

STRICT BOUNDARIES:
- ZERO Abaqus solver executions
- ZERO Abaqus datacheck executions
- ZERO PBS / HPC submissions or qsub invocations
- ZERO edits to frozen UEL f42_mixed_uel.for (CE8D5EDC...)
- ZERO edits to shared state-transfer engines under scripts/state_transfer/
- ZERO edits to package 294 (models/pandey_kumar_mode1/294_f1640_c6_cp02_held_load_r1/)
- ZERO edits to opdef registration_status and ZERO fabricated dispatcher receipts
  (GAP-F1640-10 preserved OPEN).

SCIENTIFIC ISOLATION VS PACKAGE 294 (PBS 1426465.mmaster02):
- Donor: identical stationary C5 Checkpoint 02 (1419499.mmaster02, uy = 0.0018653125442191958 mm,
  0.0 nm forward load advance, 0 C5 KKT exact-free-solve nodes).
- Nodal mapping basis (GAP-F1640-DIAG-01): identical unmodified single SpatialTransferMapper
  (nx=50) base map for all 15,558 non-tie nodes, overriding ONLY the unique symmetry-line
  tie Node 7685 (0.04025, 0.050) to Option C symmetric mean 0.5 * (host 6437 + host 6551).
- GP history transfer: identical isoparametric bilinear convex-clamped H0 (61,008 GPs).
- Companion ODB SDV layer (GAP-F1640-EXEC-04): adds the verified zero-stress 3rd layer
  (*Element, type=CPE4, elset=UMATELEM, IDs 30505..45756; *Solid Section / *Material
  COMPANION_UMAT with PROPS = 210.0, 0.3, 15252.0; *Depvar 20) and requests
  *Element Output, elset=UMATELEM -> SDV across all 5 decks and driver-generated subproblem
  decks, exercising SUBROUTINE UMAT already compiled in frozen f42_mixed_uel.for (CE8D5EDC...).
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.state_transfer.c3_int_to_c4_spatial_mapping import Mesh2D, SpatialTransferMapper
from scripts.state_transfer.isoparametric_gp_transfer import transfer_isoparametric_gp_history
from scripts.validation.audit_c5_c6_transfer_conservation_and_stationarity import (
    FROZEN_UEL_CE8_SHA256,
    compute_uel_integrals,
    evaluate_phase_kkt_and_free_solve,
    load_csv_damage,
    load_csv_displacements,
    parse_solution_inc,
    summarize_psi_exceedance,
)

# Pinned candidate identity (separate test copy from 294)
PKG_REL = "models/pandey_kumar_mode1/295_f1642_c6_cp02_held_load_opt_c_r1"
PKG_DIR = REPO_ROOT / PKG_REL
JOB_ID = "F1642_C6_CP02_HELD_LOAD_OPT_C"
REMOTE_RUN_DIR = "/scratch9/pr21vyci/runs/mode1_f1642_c6_cp02_held_load_opt_c_r1"
NOTIFICATION_EMAIL = "pr21vyci@mailserver.tu-freiberg.de"

TARGET_UY_MM = 0.0018653125442191958
CP02_DONOR_RF2_KN = 0.17944329015383154
CP02_DONOR_ETOT_KNMM = 0.0002255006134401627
CP02_DONOR_EEL_KNMM = 0.00016735882313260867
CP02_DONOR_EFRAC_KNMM = 5.814179030755405e-05

N_PHYS_ELEMS = 15252
N_PHYS_NODES = 15559
SLIT_Y_MM = 0.050
SLIT_A0_MM = 0.040
TIE_NODE_ID = 7685
TIE_LOWER_HOST_EID = 6437
TIE_UPPER_HOST_EID = 6551

# Pinned canonical sources (all git-tracked and verified clean-checkout compatible)
SOURCE_PATHS: Dict[str, Tuple[Path, str]] = {
    "anderson_accelerator": (
        REPO_ROOT / "scripts/state_transfer/anderson_acceleration.py",
        "57D004E81F97B504FD185C22AF1EB1F9176A9BEFBB6D485B0D1056AE4A44A3EE",
    ),
    "c5_mesh_inp": (
        REPO_ROOT / "models/pandey_kumar_mode1/173_c5_same_mesh_corrected_control/P173_MECHANICAL_DC.inp",
        "2357A16B0FE73461B1B2F2F3D6273F62967ED7B4849896B35C79B1FA8926AF84",
    ),
    "c6_template_iter1_mech_inp": (
        REPO_ROOT / "models/pandey_kumar_mode1/171_c6_package171_r12_c3_0_adaptive_reequilibration/P171_ITER1_MECH.inp",
        "C5F81AE967685618756AD2C88974290F6F28ECFDE6F1AAE14C668A3AE996FAD4",
    ),
    "c6_template_iter1_phase_inp": (
        REPO_ROOT / "models/pandey_kumar_mode1/171_c6_package171_r12_c3_0_adaptive_reequilibration/P171_ITER1_PHASE.inp",
        "D797267315D441C8272BCB0241BF6720CD877D1B1B8F1827770708F946EE1C13",
    ),
    "c6_template_main_inp": (
        REPO_ROOT / "models/pandey_kumar_mode1/171_c6_package171_r12_c3_0_adaptive_reequilibration/M1_C6_PACKAGE171_R12_C3_0_ADAPTIVE_REEQUILIBRATION.inp",
        "4CF715F57FF30D2B5F9B0D6064169BF44C67D5051DD924BF889CFC8BCE54BDAC",
    ),
    "c6_template_mech_dc_inp": (
        REPO_ROOT / "models/pandey_kumar_mode1/171_c6_package171_r12_c3_0_adaptive_reequilibration/P171_MECHANICAL_DC.inp",
        "D86C2798164EFD9A9896B37C2E5D32081863A7E7ED89F323B13E164015F04780",
    ),
    "c6_template_phase_dc_inp": (
        REPO_ROOT / "models/pandey_kumar_mode1/171_c6_package171_r12_c3_0_adaptive_reequilibration/P171_PHASE_DC.inp",
        "4C9315D9BCCA9DE60D1BAA07DDA61FC11EB78DA952BF66CA5A466F8FFFE9AF38",
    ),
    "cp02_d_csv": (
        REPO_ROOT / "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/nodal_phase_field_initial.csv",
        "3B640A8B70DFB4D8C49D36ACDC3853AC3683A6155377ECE02C78DD7D1C0468CE",
    ),
    "cp02_h_inc": (
        REPO_ROOT / "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/initial_conditions_solution.inc",
        "0C9D7DF05CA1FCF2FD1A0EC850210A999FD91F0034981036285249CF75B23197",
    ),
    "cp02_u_csv": (
        REPO_ROOT / "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/nodal_displacements_initial.csv",
        "D7761BE149D26A65C2EBBE87C70C002635CE4F05A6E5E04686C04B45A0824BB4",
    ),
    "frozen_uel": (
        REPO_ROOT / "models/pandey_kumar_mode1/171_c6_package171_r12_c3_0_adaptive_reequilibration/f42_mixed_uel.for",
        FROZEN_UEL_CE8_SHA256,
    ),
    "isoparametric_gp_transfer": (
        REPO_ROOT / "scripts/state_transfer/isoparametric_gp_transfer.py",
        "6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1",
    ),
    "job_notifications_sh": (
        REPO_ROOT / "scripts/hpc/notifications/job_notifications.sh",
        "41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11",
    ),
    "nodal_spatial_mapper": (
        REPO_ROOT / "scripts/state_transfer/c3_int_to_c4_spatial_mapping.py",
        "109B01623F2C24FE1B66C17F62812D575FEFB72AB700F8979B829B85D2DDBBD8",
    ),
    "odb_endpoint_extractor": (
        REPO_ROOT / "scripts/validation/extract_package148_iteration.py",
        "4EB4B445A6CC35650A6E3A14FA79B48FDF37B4AE1E27BDFC1499C751DF403CEC",
    ),
    "pdas_base_driver": (
        REPO_ROOT / "scripts/state_transfer/driver_package146_147_pdas_continuation.py",
        "9EDE833668340A41AD590CB2387F8CB72A6C9C63DE9DF6B2185A3CABD1B21265",
    ),
    "r12_driver_template": (
        REPO_ROOT / "scripts/state_transfer/driver_package171_r12_c6_coupled_pdas.py",
        "17C064184A569019E7A2BC72B7880C7F3404B0A9E92C37B2D04F4BE3BAAC7166",
    ),
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def sha256_lower(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().lower()


def write_lf_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    normalized = content.replace("\r\n", "\n")
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(normalized)


def verify_pinned_sources() -> Dict[str, str]:
    actual: Dict[str, str] = {}
    for key in sorted(SOURCE_PATHS.keys()):
        path, expected_sha = SOURCE_PATHS[key]
        if not path.is_file():
            raise FileNotFoundError(f"Missing pinned source [{key}]: {path}")
        digest = sha256_file(path)
        if digest != expected_sha:
            raise RuntimeError(
                f"Source hash mismatch for {key} ({path}): expected {expected_sha}, got {digest}"
            )
        actual[key] = digest
    return actual


def interp_node_in_c5_elem(
    mesh_c5: Mesh2D,
    u_donor: Dict[int, Tuple[float, float]],
    d_donor: Dict[int, float],
    eid: int,
    x_pt: float,
    y_pt: float,
) -> Tuple[Tuple[float, float], float]:
    """Exact bilinear interpolation of (u1, u2, d) at (x_pt, y_pt) inside rectangular C5 host eid."""
    conn = mesh_c5.elements[eid]
    xs = [mesh_c5.nodes[n][0] for n in conn]
    ys = [mesh_c5.nodes[n][1] for n in conn]
    xmin, xmax = min(xs), max(xs)
    ymin, ymax = min(ys), max(ys)
    xi = 2.0 * (x_pt - xmin) / (xmax - xmin) - 1.0
    eta = 2.0 * (y_pt - ymin) / (ymax - ymin) - 1.0
    weights: List[float] = []
    for n in conn:
        nx_v, ny_v = mesh_c5.nodes[n]
        sx = -1.0 if abs(nx_v - xmin) < abs(nx_v - xmax) else 1.0
        sy = -1.0 if abs(ny_v - ymin) < abs(ny_v - ymax) else 1.0
        weights.append(0.25 * (1.0 + sx * xi) * (1.0 + sy * eta))
    u1 = sum(weights[i] * u_donor[conn[i]][0] for i in range(4))
    u2 = sum(weights[i] * u_donor[conn[i]][1] for i in range(4))
    dv = sum(weights[i] * d_donor[conn[i]] for i in range(4))
    return (u1, u2), dv


def format_umatelem_block(mesh_c6: Mesh2D) -> str:
    """
    Build Layer 3 companion visualizer CPE4 element block (elset=UMATELEM,
    IDs 30505..45756 = 2*N_PHYS + eid) matching frozen f42_mixed_uel.for SUBROUTINE UMAT
    (lines 839-907, PHYSIDX = NOEL - 2*N_PHYS) and extract_package148_iteration.py.
    """
    lines = ["*Element, type=CPE4, elset=UMATELEM"]
    for eid in sorted(mesh_c6.elements.keys()):
        n1, n2, n3, n4 = mesh_c6.elements[eid]
        umat_eid = 2 * N_PHYS_ELEMS + eid
        lines.append(f"{umat_eid:8d},{n1:9d},{n2:9d},{n3:9d},{n4:9d}")
    return "\n".join(lines) + "\n"


COMPANION_UMAT_MATERIAL_BLOCK = (
    "** ----------------------------------------------------------\n"
    "** COMPANION VISUALIZER UMAT (GAP-F1640-EXEC-04 ODB SDV OUTPUT)\n"
    "** Zero-stress CPE4 overlay (DDSDDE diag 1e-11, SSE=0) exporting\n"
    "** STATEV(1)=d, (2)=H, (14)=d, (15)=g(d), (16)=H, (17)=E_frac, (18)=E_elas\n"
    "** ----------------------------------------------------------\n"
    "*Solid Section, elset=UMATELEM, material=COMPANION_UMAT\n"
    "*Material, name=COMPANION_UMAT\n"
    "*User Material, constants=3\n"
    "210.0, 0.3, 15252.0\n"
    "*Depvar\n"
    "20\n"
)


def inject_companion_umat_and_sdv(inp_text: str, umatelem_block: str) -> str:
    """
    Upgrade a C6 2-layer (U1/U2) deck into the verified 3-layer (U1/U2/UMATELEM CPE4)
    architecture with *Element Output, elset=UMATELEM -> SDV.
    """
    txt = inp_text.replace("\r\n", "\n")

    # 1. Insert Layer 3 UMATELEM elements immediately before NODE SETS banner
    ns_anchor = (
        "** ----------------------------------------------------------\n"
        "** NODE SETS\n"
        "** ----------------------------------------------------------\n"
    )
    if txt.count(ns_anchor) != 1:
        raise RuntimeError(f"Expected exact single NODE SETS anchor, found {txt.count(ns_anchor)}")
    txt = txt.replace(ns_anchor, umatelem_block + ns_anchor, 1)

    # 2. Insert *Solid Section / *Material COMPANION_UMAT / *Depvar 20 after MECH_QUADS UEL property
    uel_anchor = "*Uel Property, elset=MECH_QUADS\n0.0075, 0.0027, 210.0, 0.3, 1.0e-7, 15252\n"
    if txt.count(uel_anchor) != 1:
        raise RuntimeError(f"Expected exact single MECH_QUADS UEL property anchor, found {txt.count(uel_anchor)}")
    txt = txt.replace(uel_anchor, uel_anchor + COMPANION_UMAT_MATERIAL_BLOCK, 1)

    # 3. Ensure *Element Output, elset=UMATELEM -> SDV in step output block
    old_el_out = "*Element Output, elset=MECH_QUADS\nSDV\n"
    new_el_out = "*Element Output, elset=UMATELEM\nSDV\n"
    if old_el_out in txt:
        if txt.count(old_el_out) != 1:
            raise RuntimeError("Unexpected multiple MECH_QUADS Element Output blocks")
        txt = txt.replace(old_el_out, new_el_out, 1)
    else:
        end_step = "*End Step"
        if txt.count(end_step) != 1:
            raise RuntimeError(f"Expected exact single *End Step anchor, found {txt.count(end_step)}")
        txt = txt.replace(end_step, new_el_out + end_step, 1)

    if "*Element Output, elset=MECH_QUADS" in txt:
        raise RuntimeError("Residual ineffective *Element Output, elset=MECH_QUADS remains")
    if "*Element, type=CPE4, elset=UMATELEM" not in txt or "*Element Output, elset=UMATELEM\nSDV\n" not in txt:
        raise RuntimeError("Failed to inject UMATELEM companion layer and SDV output")
    return txt


def build_package_local_driver(src_text: str) -> str:
    """
    Create the package-local F1642 driver from driver_package171_r12_c6_coupled_pdas.py.

    Addresses GAP-C5C6-07 and GAP-F1640-EXEC-04 ONLY inside the package-local copy:
      1. Replace untracked c4_to_c5_spatial_mapping import with committed
         c3_int_to_c4_spatial_mapping.Mesh2D.
      2. Bind CP02 donor reference constants and target_uy_mm fail-closed from PACKAGE_MANIFEST.json.
      3. Bind master deck to F1642_C6_CP02_HELD_LOAD_OPT_C.inp and isolate step/job names.
      4. Request *Element Output, elset=UMATELEM -> SDV in every synthesized subproblem deck
         (closing GAP-F1640-EXEC-04 for ODB SDV1/SDV14/SDV17/SDV18 verification).
    """
    replacements: List[Tuple[str, str]] = [
        (
            "   - History mapped from accepted C5 Checkpoint 03 (Job 1419566.mmaster02, uy = 0.0018703125 mm)",
            "   - History mapped from stationary C5 Checkpoint 02 (Job 1419499.mmaster02, uy = 0.0018653125442191958 mm; F1642 Option C package-local copy)",
        ),
        (
            "from scripts.state_transfer.c4_to_c5_spatial_mapping import Mesh2D, QUAD_GP_LOCAL",
            "from scripts.state_transfer.c3_int_to_c4_spatial_mapping import Mesh2D",
        ),
        (
            "DONOR_REFERENCE_FORCE_KN = 0.17992419004440308\n"
            "DONOR_REFERENCE_TOTAL_ENERGY_KNMM = 0.00022639903\n"
            "DONOR_REFERENCE_ELASTIC_ENERGY_KNMM = 0.00020088927\n"
            "DONOR_REFERENCE_FRACTURE_ENERGY_KNMM = 0.00002550976",
            "DONOR_REFERENCE_FORCE_KN = 0.17944329015383154\n"
            "DONOR_REFERENCE_TOTAL_ENERGY_KNMM = 0.0002255006134401627\n"
            "DONOR_REFERENCE_ELASTIC_ENERGY_KNMM = 0.00016735882313260867\n"
            "DONOR_REFERENCE_FRACTURE_ENERGY_KNMM = 5.814179030755405e-05",
        ),
        (
            '        deck_path = self.package / "M1_C6_PACKAGE171_R12_C3_0_ADAPTIVE_REEQUILIBRATION.inp"\n'
            '        if not deck_path.is_file():\n'
            '            deck_path = self.package / "M1_C6_PACKAGE171_R11_C3_0_ADAPTIVE_REEQUILIBRATION.inp"\n'
            '        if not deck_path.is_file():\n'
            '            deck_path = self.package / "M1_C6_PACKAGE171_R10_C3_0_ADAPTIVE_REEQUILIBRATION.inp"\n'
            '        if not deck_path.is_file():\n'
            '            deck_path = self.package / "M1_C6_PACKAGE171_R9_C3_0_ADAPTIVE_REEQUILIBRATION.inp"\n'
            '        if not deck_path.is_file():\n'
            '            deck_path = self.package / "M1_C6_PACKAGE171_R8_C3_0_ADAPTIVE_REEQUILIBRATION.inp"',
            f'        deck_path = self.package / "{JOB_ID}.inp"\n'
            '        if not deck_path.is_file():\n'
            '            raise FileNotFoundError(f"Missing F1642 master deck: {deck_path}")',
        ),
        (
            '        target_source = manifest.get("donor_source", {})\n'
            '        self.target_uy = float(target_source.get("target_uy_mm", 0.0018703125442191958))\n'
            '        print(f"Loaded Package 171-R12: 15,252 quads, 15,559 nodes, target_uy = {self.target_uy:.10g} mm")',
            '        target_source = manifest.get("donor_source", {})\n'
            '        if "target_uy_mm" not in target_source:\n'
            '            raise KeyError("PACKAGE_MANIFEST.json missing donor_source.target_uy_mm (fail-closed F1642 guard)")\n'
            '        self.target_uy = float(target_source["target_uy_mm"])\n'
            '        if abs(self.target_uy - 0.0018653125442191958) > 1.0e-15:\n'
            '            raise ValueError(f"F1642 held-load mismatch: expected CP02 0.0018653125442191958 mm, got {self.target_uy}")\n'
            '        global DONOR_REFERENCE_FORCE_KN, DONOR_REFERENCE_TOTAL_ENERGY_KNMM\n'
            '        global DONOR_REFERENCE_ELASTIC_ENERGY_KNMM, DONOR_REFERENCE_FRACTURE_ENERGY_KNMM\n'
            '        DONOR_REFERENCE_FORCE_KN = float(target_source["donor_reference_force_kN"])\n'
            '        DONOR_REFERENCE_TOTAL_ENERGY_KNMM = float(target_source["donor_reference_total_energy_kNmm"])\n'
            '        DONOR_REFERENCE_ELASTIC_ENERGY_KNMM = float(target_source["donor_reference_elastic_energy_kNmm"])\n'
            '        DONOR_REFERENCE_FRACTURE_ENERGY_KNMM = float(target_source["donor_reference_fracture_energy_kNmm"])\n'
            '        print(f"Loaded Package F1642 (295, Option C): 15,252 quads, 15,559 nodes, target_uy = {self.target_uy:.10g} mm")',
        ),
        (
            '            f"*Step, name=C3_0_Step{step_idx}_{role}, nlgeom=NO, inc=1\\n",',
            '            f"*Step, name=F1642_Step{step_idx}_{role}, nlgeom=NO, inc=1\\n",',
        ),
        (
            '            "*Element Output, elset=MECH_QUADS\\nSDV\\n",',
            '            "*Element Output, elset=UMATELEM\\nSDV\\n",',
        ),
        (
            '        step_name = f"C3_0_Step{step_idx}_{role}"',
            '        step_name = f"F1642_Step{step_idx}_{role}"',
        ),
        (
            '        job = f"M1_C6_P171_R12_{role.upper()}_O{outer:02d}"',
            '        job = f"F1642_C6_OPT_C_{role.upper()}_O{outer:02d}"',
        ),
    ]
    out = src_text.replace("\r\n", "\n")
    for old, new in replacements:
        count = out.count(old)
        if count != 1:
            raise RuntimeError(f"Expected exact single match ({count}) for F1642 driver patch target:\n{old}")
        out = out.replace(old, new)
    if (
        "c4_to_c5_spatial_mapping" in out
        or "0.0018703125442191958" in out
        or "0.17992419004440308" in out
        or "0.00022639903" in out
        or "*Element Output, elset=MECH_QUADS" in out
    ):
        raise RuntimeError("Residual untracked import, CP03 constant, or MECH_QUADS SDV card detected in F1642 driver")
    return out


def patch_mech_or_main_deck(template_path: Path, umatelem_block: str) -> str:
    txt = template_path.read_text(encoding="utf-8").replace("\r\n", "\n")
    repls = [
        (
            "** Mode-I Method C Stage C3-0 Re-Equilibration on Candidate C6 Mesh",
            "** Mode-I Method C F1642 Held-Load Re-Equilibration on C6 Mesh (CP02 -> C6, Option C Symmetric Mean)",
        ),
        (
            "** Prescribed Fixed Target: uy = 0.0018703125 mm",
            f"** Prescribed Fixed Target: uy = {TARGET_UY_MM:.16g} mm (CP02 held load, Option C Node 7685)",
        ),
        (
            "** Task: F1598 (Adaptive Remeshing)",
            "** Task: F1642 (Offline Candidate Preparation, 0.0 nm advance, 3-layer UMATELEM SDV)",
        ),
        ("N_RP, 2, 2, 0.0018703125442191958", f"N_RP, 2, 2, {TARGET_UY_MM:.17g}"),
        ("*Step, name=C3_0_REEQUILIBRATION,", "*Step, name=F1642_REEQUILIBRATION,"),
    ]
    for old, new in repls:
        if old in txt:
            txt = txt.replace(old, new)
    if "0.0018703125" in txt or "F1598" in txt:
        raise RuntimeError(f"Residual CP03/F1598 token in {template_path.name}")
    return inject_companion_umat_and_sdv(txt, umatelem_block)


def build_phase_deck_from_template(
    template_path: Path,
    u_c6: Dict[int, Tuple[float, float]],
    num_nodes: int,
    umatelem_block: str,
) -> str:
    lines = template_path.read_text(encoding="utf-8").replace("\r\n", "\n").splitlines()
    inc_idx = lines.index("*INCLUDE, INPUT=initial_conditions_solution.inc")
    active_idx = lines.index("*INCLUDE, INPUT=active_set_boundary_cards.inc")
    header_lines = lines[: inc_idx + 1]
    tail_lines = lines[active_idx:]
    step_lines = lines[inc_idx + 1 : inc_idx + 5]
    if step_lines[-1].strip() != "*Boundary":
        raise RuntimeError(f"Unexpected phase step header in {template_path.name}: {step_lines}")

    header_txt = "\n".join(header_lines)
    header_txt = (
        header_txt.replace(
            "** Mode-I Method C Stage C3-0 Re-Equilibration on Candidate C6 Mesh",
            "** Mode-I Method C F1642 Held-Load Re-Equilibration on C6 Mesh (CP02 -> C6, Option C Symmetric Mean)",
        )
        .replace(
            "** Prescribed Fixed Target: uy = 0.0018703125 mm",
            f"** Prescribed Fixed Target: uy = {TARGET_UY_MM:.16g} mm (CP02 held load, Option C Node 7685)",
        )
        .replace(
            "** Task: F1598 (Adaptive Remeshing)",
            "** Task: F1642 (Offline Candidate Preparation, 0.0 nm advance, 3-layer UMATELEM SDV)",
        )
    )
    if "0.0018703125" in header_txt or "F1598" in header_txt:
        raise RuntimeError(f"Residual CP03/F1598 token in phase header {template_path.name}")

    bc_lines: List[str] = []
    for nid in range(1, num_nodes + 1):
        ux, uy = u_c6[nid]
        bc_lines.append(f"{nid}, 1, 1, {ux:.17g}")
        bc_lines.append(f"{nid}, 2, 2, {uy:.17g}")

    assembled = "\n".join([header_txt] + step_lines + bc_lines + tail_lines) + "\n"
    return inject_companion_umat_and_sdv(assembled, umatelem_block)


def format_solution_inc(h_gp: Dict[Tuple[int, int], float], element_ids: List[int]) -> str:
    lines = ["*Initial Conditions, type=SOLUTION"]
    for eid in element_ids:
        h1 = h_gp[(eid, 1)]
        h2 = h_gp[(eid, 2)]
        h3 = h_gp[(eid, 3)]
        h4 = h_gp[(eid, 4)]
        lines.append(f"{eid}, 0, 0, 0, 0, 0, 0, 0")
        lines.append(f"0, {h1:.17e}, {h2:.17e}, {h3:.17e}, {h4:.17e}, 0, 0, 0")
        lines.append("0, 0, 0")
    return "\n".join(lines) + "\n"


def build_smoke_import_py(u_7685: Tuple[float, float], d_7685: float) -> str:
    return f'''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Non-solving offline/remote preflight smoke test for F1642 (295, Option C) PDAS driver:
- Imports package-local remediated driver_f1642_cp02_c6_opt_c_coupled_pdas.py
- Verifies zero reliance on untracked c4_to_c5_spatial_mapping.py
- Executes driver.load() on the package directory
- Asserts 15,252 elements, 15,559 nodes, 61,008 GP histories, CP02 held uy,
  Node 7685 Option C symmetric mean, and 3-layer UMATELEM SDV deck synthesis.
"""

import sys
from pathlib import Path

sys.dont_write_bytecode = True
cur_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(cur_dir))
if (cur_dir / "runtime").is_dir():
    sys.path.insert(0, str(cur_dir / "runtime"))
if len(cur_dir.parents) >= 3 and (cur_dir.parents[2] / "scripts").is_dir():
    sys.path.insert(0, str(cur_dir.parents[2]))

import driver_f1642_cp02_c6_opt_c_coupled_pdas as f1642_drv

driver = f1642_drv.Package171R12C6PDASDriver(
    package=cur_dir,
    output=cur_dir / "smoke_out",
    extractor=cur_dir / "smoke_import.py",
)
driver.load()
assert len(driver.mesh.elements) == 15252, f"Expected 15252 elements, got {{len(driver.mesh.elements)}}"
assert len(driver.mesh.nodes) == 15559, f"Expected 15559 nodes, got {{len(driver.mesh.nodes)}}"
assert len(driver.u0) == 15559
assert len(driver.d0) == 15559
assert len(driver.h0) == 61008, f"Expected 61008 GPs, got {{len(driver.h0)}}"
assert abs(driver.target_uy - 0.0018653125442191958) <= 1.0e-15
assert abs(driver.u0[7685][0] - ({u_7685[0]:.17e})) <= 1.0e-15
assert abs(driver.u0[7685][1] - ({u_7685[1]:.17e})) <= 1.0e-15
assert abs(driver.d0[7685] - ({d_7685:.17e})) <= 1.0e-15
assert abs(f1642_drv.DONOR_REFERENCE_FORCE_KN - 0.17944329015383154) <= 1.0e-12
assert abs(f1642_drv.DONOR_REFERENCE_TOTAL_ENERGY_KNMM - 0.0002255006134401627) <= 1.0e-12
assert "c4_to_c5_spatial_mapping" not in sys.modules
mech_txt = driver._deck(1, "mechanical", driver.d0, set(), driver.u0, driver.h0, driver.target_uy)
phase_txt = driver._deck(1, "phase", driver.d0, {{1}}, driver.u0, driver.h0, driver.target_uy)
assert "*Element, type=CPE4, elset=UMATELEM" in mech_txt and "*Element, type=CPE4, elset=UMATELEM" in phase_txt
assert "*Element Output, elset=UMATELEM\\nSDV\\n" in mech_txt and "*Element Output, elset=UMATELEM\\nSDV\\n" in phase_txt
print("F1642_SMOKE_IMPORT_PASS")
'''


def build_run_datacheck_sh() -> str:
    return """#!/bin/bash
set -euo pipefail
RUN_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${RUN_DIR}"

if ! type module >/dev/null 2>&1; then
    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true
fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023
command -v ifort

for dc_name in F1642_MECHANICAL_DC F1642_PHASE_DC F1642_ITER1_MECH F1642_ITER1_PHASE; do
    echo "=== Running Datacheck (${dc_name}) ==="
    abaqus job="${dc_name}" user=f42_mixed_uel.for input="${dc_name}.inp" cpus=1 memory="8 gb" datacheck interactive > "${dc_name}.stdout.txt" 2>&1
    test -f "${dc_name}.dat"
    grep -q 'THE ANALYSIS HAS COMPLETED SUCCESSFULLY' "${dc_name}.dat" || grep -q 'ANALYSIS DATACHECK COMPLETE' "${dc_name}.dat"
    if grep -q '\\*\\*\\*ERROR' "${dc_name}.dat"; then
        echo "${dc_name}: DATACHECK_ERROR"
        exit 66
    fi
    echo "${dc_name}: AUTHENTIC_DATACHECK_PASS"
done
"""


def build_pbs_script() -> str:
    return f"""#!/bin/bash
#PBS -N {JOB_ID}
#PBS -l select=1:ncpus=1:mem=16gb
#PBS -l walltime=08:00:00
#PBS -q entry_imfdfkmq
#PBS -j oe
#PBS -r n
#PBS -o {REMOTE_RUN_DIR}/pbs_execution.log
#PBS -m abe
#PBS -M {NOTIFICATION_EMAIL}

set -euo pipefail
RUN_DIR="{REMOTE_RUN_DIR}"
cd "${{RUN_DIR}}"

export JOB_NAME="{JOB_ID}"
export NOTIFICATION_CONFIG="${{NOTIFICATION_CONFIG:-${{HOME}}/.config/adaptive-remeshing/notifications.env}}"
source "${{RUN_DIR}}/job_notifications.sh"
notification_load_config
notification_install_terminal_trap
notify_start

if ! type module >/dev/null 2>&1; then
    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true
fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023
command -v ifort

repo="${{RUN_DIR}}/runtime"
PYTHONPATH="${{RUN_DIR}}:${{repo}}:${{PYTHONPATH:-}}" python3 "${{RUN_DIR}}/driver_f1642_cp02_c6_opt_c_coupled_pdas.py" \\
    --package "${{RUN_DIR}}" \\
    --output "${{RUN_DIR}}/equilibration_${{PBS_JOBID}}" \\
    --extractor "${{repo}}/scripts/validation/extract_package148_iteration.py" \\
    --memory-gb 16 \\
    --timeout 25200 \\
    --max-outer 140 \\
    --omega-d-stage1 0.50 \\
    --omega-d-stage2 0.85 \\
    --omega-u-stage1 1.00 \\
    --omega-u-stage2 0.85 \\
    --no-anderson \\
    --max-active-cardinality 500 \\
    --max-symmetric-diff 10 \\
    --max-added-nodes 0 \\
    --stabilization-window 3 \\
    --rollback-factor 1.05 \\
    --divergence-factor 1.50 \\
    --catastrophic-delta-d-cap 0.05
EXIT_CODE=$?

echo "F1642 C5(CP02)->C6 Option C Held-Load Re-equilibration finished with exit code: ${{EXIT_CODE}}"
exit ${{EXIT_CODE}}
"""


def build_markdown_report(pkg_manifest: Dict[str, Any], dry_report: Dict[str, Any], pkg_dir: Path) -> str:
    t0 = pkg_manifest["offline_t0_transfer_verification"]
    n7 = pkg_manifest["node_7685_selection"]
    files = pkg_manifest["files"]
    pkg_manifest_sha = sha256_file(pkg_dir / "PACKAGE_MANIFEST.json")
    auth_manifest_sha = sha256_file(pkg_dir / f"{JOB_ID}_AUTHORIZATION.json")

    file_rows = "\n".join(
        f"| `{fname}` | `{meta['size_bytes']}` | `{meta['sha256']}` |"
        for fname, meta in sorted(files.items())
    )
    file_rows += f"\n| `PACKAGE_MANIFEST.json` | `{(pkg_dir / 'PACKAGE_MANIFEST.json').stat().st_size}` | `{pkg_manifest_sha}` |"
    file_rows += (
        f"\n| `{JOB_ID}_AUTHORIZATION.json` | "
        f"`{(pkg_dir / f'{JOB_ID}_AUTHORIZATION.json').stat().st_size}` | `{auth_manifest_sha}` |"
    )

    return f"""# Method C `F1642` (`CP02 -> C6`, Option C Symmetric Mean, 3-Layer `UMATELEM` `SDV`) Offline Package Build & Dry-Run Report

- **Candidate / Job ID:** `{JOB_ID}`
- **Package Directory:** `{PKG_REL}/` (separate test copy; `294_f1640_c6_cp02_held_load_r1/` untouched)
- **Goal ID:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`master_goal_status = OPEN`)
- **Authorization Boundary:** **100% OFFLINE BUILD & DRY-RUN ONLY** (`0` Abaqus solver runs, `0` datachecks, `0` PBS submissions, `0` edits to frozen UEL `CE8D5EDC...`, shared engines, package `294`, or opdef `registration_status`, `0` fabricated dispatcher receipts; `GAP-F1640-10` preserved OPEN).
- **Predecessor Validated Review:** `HND-METHODC-F1640-DIAG-20261207-001` (`APPROVE`, `6844314BBCBC9713...`, directing offline-only F1642 package build).

---

## 1. Scientific Isolation & Single-Variable Design vs Package `294` (`1426465.mmaster02`)

1. **Identical Donor, Load, GP History & Controls:**
   - Donor: stationary `C5` Checkpoint 02 (`1419499.mmaster02`, `u_y = {TARGET_UY_MM:.17g}` mm, `0.0` nm forward advance, `RF2 = {CP02_DONOR_RF2_KN:.17g}` kN, `E_el = {CP02_DONOR_EEL_KNMM:.17g}` kN·mm, `E_frac = {CP02_DONOR_EFRAC_KNMM:.17g}` kN·mm, `E_tot = {CP02_DONOR_ETOT_KNMM:.17g}` kN·mm, `0` `C5` KKT exact-free-solve nodes).
   - Controls: frozen UEL `f42_mixed_uel.for` (`{FROZEN_UEL_CE8_SHA256}`), `1` CPU serial / `16` GB / `8` h / `--max-outer 140` / `--no-anderson`, damped Picard `0.50 -> 0.85` / `1.00 -> 0.85`, `max_submissions = 1`, `automatic_retry = false`.
2. **Single Scientific Variable Changed — Node `7685` Option C Symmetric Mean:**
   - Mapper basis (`GAP-F1640-DIAG-01`): identical unmodified single `SpatialTransferMapper(nx=50)` base map for all `15,558` other nodes (byte-identical/value-identical to `294`), overriding **only** unique symmetry-line tie Node `7685` `(0.04025, 0.050)` to the exact arithmetic mean of C5 lower host `6437` and upper host `6551`:
     - Lower host `6437` (Option A / `294`): `u = ({n7['host_6437_lower_u_mm'][0]:.17e}, {n7['host_6437_lower_u_mm'][1]:.17e})` mm, `d = {n7['host_6437_lower_d']:.17e}`
     - Upper host `6551` (Option B): `u = ({n7['host_6551_upper_u_mm'][0]:.17e}, {n7['host_6551_upper_u_mm'][1]:.17e})` mm, `d = {n7['host_6551_upper_d']:.17e}`
     - **Option C Symmetric Mean (`F1642`)**: `u = ({n7['u_7685_mm'][0]:.17e}, {n7['u_7685_mm'][1]:.17e})` mm, `d = {n7['d_7685']:.17e}`
   - All `61,008` GP histories `H_0` (`initial_conditions_solution.inc`) are bitwise identical to `294`.
3. **Diagnostic Instrumentation Upgrade (`GAP-F1640-EXEC-04` — ODB `SDV` Output):**
   - Adds the verified zero-stress 3rd companion visualizer layer (`*Element, type=CPE4, elset=UMATELEM`, IDs `30505..45756 = 2*15252 + eid`; `*Solid Section, elset=UMATELEM, material=COMPANION_UMAT`; `*User Material, constants=3` -> `210.0, 0.3, 15252.0`; `*Depvar` -> `20`) and requests `*Element Output, elset=UMATELEM -> SDV` across all 5 `.inp` decks and every driver-synthesized subproblem deck, exercising `SUBROUTINE UMAT` (lines 839–907) already compiled in frozen `f42_mixed_uel.for` (`SDV1=d`, `SDV2=H`, `SDV14=d`, `SDV15=g(d)`, `SDV16=H`, `SDV17=E_frac`, `SDV18=E_elas`, `SDV19=psi_f`, `SDV20=psi_e`) with zero edits to the UEL and zero residual stress (`STRESS=0`, `SSE=0`, `DDSDDE_ii=1e-11`).

---

## 2. Offline `t_0` Transfer Verification & Clarifications (`GAP-F1640-DIAG-01..03`)

| Quantity | `F1642` (`295`, Option C, `nx=50`) | Reviewed Matrix Target | Status |
| :--- | :---: | :---: | :---: |
| Mapped physical nodes / rejected / slit violations | `{t0['nodes_mapped']}` / `{t0['rejected_nodes']}` / `{t0['slit_flank_violations']}` | `15559` / `0` / `0` | PASS |
| Nonuniform GP history elements | `{t0['nonuniform_h_elements']}` (`{t0['nonuniform_h_pct']:.2f}%`) | `> 99%` | PASS |
| `E_el` drift vs `CP02` | `{t0['e_elas_drift_vs_cp02_pct']:+.4f}%` | `+0.681%` | MATCH |
| `E_frac` drift vs `CP02` | `{t0['e_frac_drift_vs_cp02_pct']:+.4f}%` | `+0.0003%` | MATCH |
| `E_tot` drift vs `CP02` | `{t0['e_tot_drift_vs_cp02_pct']:+.4f}%` | `+0.5058%` (`<= 2%`) | MATCH |
| `int_H` drift vs `CP02` (proposed diagnostic) | `{t0['int_h_drift_vs_cp02_pct']:+.6f}%` | `-0.0033%` | MATCH |
| `psi_max` [kN/mm²] | `{t0['psi_max_kN_per_mm2']:.2f}` (`{t0['psi_max_kN_per_mm2']:.6f}`) | `87.90` | MATCH |
| `psi > H_0` exceeding GPs (`nx=50` base map) | `{t0['psi_exceeding_h0_gp_count']}` | `6693` (`nx=50`) | MATCH |
| `t_0` KKT exact-free-solve PDAS free nodes | `{t0['d0_h0_pdas_free_nodes']}` | `1302` | MATCH |
| `t_0` exact free solve `max |dd|` | `{t0['d0_h0_exact_free_solve_max_abs_dd']:.4e}` | `7.5521e-03` | MATCH |

- **`GAP-F1640-DIAG-01` (Mapper Basis Explicit):** This package uses the single `SpatialTransferMapper(nx=50)` base map with only Node `7685` overridden to Option C, yielding `6,693` exceeding GPs (vs `6,700` under `nx=120` in the `F1640-DEF` audit, differing by 7 near-threshold GPs with `|psi - H_0| <= 5.3568e-15` kN/mm²).
- **`GAP-F1640-DIAG-02` (PDAS Free-Node Terminology Footnote):** Throughout the `C5 -> C6` stationarity audits and this package manifest, `"0 C5 PDAS free nodes"` for `CP01`/`CP02` denotes the **KKT exact-free-solve stationarity count** (nodes that move when irreversibility bounds are released at fixed `H`), whereas the committed `CP01` driver summary field `pdas_free_nodes_count = 11,428` denotes the **driver active-set bookkeeping partition** (`1,850` active + `11,428` free = `13,278` C5 nodes). Both numbers are exact under their respective definitions.
- **`GAP-F1640-DIAG-03` (Diagnostic Capacity `RF2_est` Basis):** The indicative `1426465` capacity estimate `RF2_est = 0.17077` kN in the offline diagnostic was scaled from the `1426465` Outer-1 measured `RF2` (`0.180096` kN); scaling from the `CP02` donor `RF2` (`0.179443` kN) yields `0.17016` kN (`0.36%` basis difference, immaterial to the order-of-magnitude estimate).

---

## 3. Predeclared Acceptance Thresholds & Governance Status

- **Predeclared Physical Acceptance Gates (for any future reviewed execution):**
  `Delta d <= 1e-5`, `Delta u <= 1e-9` mm, `Delta H <= 1e-4` kN/mm², `KKT <= 1e-6`, **strict all-outer raw healing `>= -1e-6`** (every outer iteration checked, not final outer alone), `|Delta RF2| <= 2%`, `|Delta E_tot| <= 2%` vs `CP02` (`0.17944329` kN, `0.00022550061` kN·mm), plus ODB `UMATELEM` `SDV1/SDV14/SDV17/SDV18` verification.
- **Offline Dry-Run Checks:** All checks PASSED (`pinned_sources_verified = {dry_report['dry_run_checks']['pinned_sources_verified']}`, `lf_newlines_verified = True`, `driver_load_verified = True`, `driver_deck_mech_phase_synthesis_verified = True`, `umatelem_sdv_verified_all_decks = True`, `smoke_import_returncode = 0`, `mode1_gate_schema_valid = True`, `mode1_gate_manifest_sha256 = {dry_report['dry_run_checks']['mode1_gate_manifest_sha256']}`, `pbs_dual_channel_directives_present = True`).
- **`GAP-F1640-10` Preserved OPEN:** No datacheck or PBS submission is authorized by this offline build. Any future execution requires BOTH independent review approval of this package AND repair or explicit user governance decision on `GAP-F1640-10`.

---

## 4. Complete 18-File Package Manifest (Deterministic SHA-256)

| File | Size [B] | SHA-256 |
| :--- | :---: | :--- |
{file_rows}
"""


def build_package(
    pkg_dir: Path = PKG_DIR,
    write_dry_run_report: bool = True,
    write_md_report: bool = True,
) -> Dict[str, Any]:
    pinned_sources = verify_pinned_sources()

    mesh_c5 = Mesh2D.from_inp(SOURCE_PATHS["c5_mesh_inp"][0], name="C5_12996", max_physical_node=13278)
    mesh_c6 = Mesh2D.from_inp(SOURCE_PATHS["c6_template_main_inp"][0], name="C6_15252", max_physical_node=N_PHYS_NODES)

    u_cp02 = load_csv_displacements(SOURCE_PATHS["cp02_u_csv"][0])
    d_cp02 = load_csv_damage(SOURCE_PATHS["cp02_d_csv"][0])
    h_cp02 = parse_solution_inc(SOURCE_PATHS["cp02_h_inc"][0])

    # Shared unmodified SpatialTransferMapper (nx=50 default) for all 15,558 non-tie nodes
    mapper = SpatialTransferMapper(mesh_c5, mesh_c6)
    node_map, map_stats, rejected_nodes = mapper.build_node_transfer_map()
    if rejected_nodes or len(node_map) != N_PHYS_NODES:
        raise RuntimeError(f"Nodal mapping coverage failure: mapped={len(node_map)}, rejected={len(rejected_nodes)}")
    if node_map[TIE_NODE_ID]["host_eid"] != TIE_LOWER_HOST_EID:
        raise RuntimeError(
            f"Base nx=50 mapper invariant failed: expected Node {TIE_NODE_ID} host_eid={TIE_LOWER_HOST_EID}, "
            f"got {node_map[TIE_NODE_ID]['host_eid']}"
        )

    u_c6: Dict[int, Tuple[float, float]] = {}
    d_c6: Dict[int, float] = {}
    for nid, info in node_map.items():
        conn = mesh_c5.elements[info["host_eid"]]
        w = info["weights"]
        u_c6[nid] = (
            sum(w[i] * u_cp02[conn[i]][0] for i in range(4)),
            sum(w[i] * u_cp02[conn[i]][1] for i in range(4)),
        )
        d_c6[nid] = min(1.0, max(0.0, sum(w[i] * d_cp02[conn[i]] for i in range(4))))

    # Option C override STRICTLY at unique symmetry-line tie Node 7685 (0.04025, 0.050)
    x7, y7 = mesh_c6.nodes[TIE_NODE_ID]
    if abs(x7 - 0.04025) > 1.0e-12 or abs(y7 - 0.050) > 1.0e-12:
        raise RuntimeError(f"Unexpected Node {TIE_NODE_ID} coordinates: ({x7}, {y7})")
    u_lower, d_lower = interp_node_in_c5_elem(mesh_c5, u_cp02, d_cp02, TIE_LOWER_HOST_EID, x7, y7)
    u_upper, d_upper = interp_node_in_c5_elem(mesh_c5, u_cp02, d_cp02, TIE_UPPER_HOST_EID, x7, y7)
    if abs(d_c6[TIE_NODE_ID] - d_lower) > 1.0e-12:
        raise RuntimeError("Option A base-map sanity check at Node 7685 failed")
    u_c6[TIE_NODE_ID] = (0.5 * (u_lower[0] + u_upper[0]), 0.5 * (u_lower[1] + u_upper[1]))
    d_c6[TIE_NODE_ID] = min(1.0, max(0.0, 0.5 * (d_lower + d_upper)))

    # Enforce slit flank provenance check across all 96 seam pairs
    seam_violations = 0
    for lo_n, hi_n, _x in mesh_c6.seam_pairs:
        if mesh_c5.element_flank[node_map[lo_n]["host_eid"]] != "LOWER":
            seam_violations += 1
        if mesh_c5.element_flank[node_map[hi_n]["host_eid"]] != "UPPER":
            seam_violations += 1
    if seam_violations != 0:
        raise RuntimeError(f"Slit flank violation count nonzero: {seam_violations}")

    h_res = transfer_isoparametric_gp_history(
        donor_mesh={"nodes": mesh_c5.nodes, "elements": mesh_c5.elements},
        donor_history_dict=h_cp02,
        receiver_mesh={
            "nodes": mesh_c6.nodes,
            "elements": mesh_c6.elements,
            "coincident_slit_pairs": [(p[0], p[1]) for p in mesh_c6.seam_pairs],
        },
        limiter_mode="convex_clamp",
        slit_y=SLIT_Y_MM,
        slit_a0=SLIT_A0_MM,
        bin_size=0.005,
    )
    h_c6 = {(eid, g + 1): vals[g] for eid, vals in h_res["transferred_history"].items() for g in range(4)}

    integ_c5 = compute_uel_integrals(mesh_c5, u_cp02, d_cp02, h_cp02)
    integ_c6 = compute_uel_integrals(mesh_c6, u_c6, d_c6, h_c6)
    exc_c6 = summarize_psi_exceedance(mesh_c6, integ_c6["psi_gp"], h_c6, top_n=5)
    kkt_c6 = evaluate_phase_kkt_and_free_solve(mesh_c6, d_c6, h_c6)

    nonuniform_count = sum(
        1 for eid in mesh_c6.elements if len({round(h_c6[(eid, g)], 14) for g in range(1, 5)}) > 1
    )
    nonuniform_pct = 100.0 * nonuniform_count / len(mesh_c6.elements)
    e_elas_drift_pct = 100.0 * (integ_c6["e_elas_kNmm"] - integ_c5["e_elas_kNmm"]) / integ_c5["e_elas_kNmm"]
    e_frac_drift_pct = 100.0 * (integ_c6["e_frac_kNmm"] - integ_c5["e_frac_kNmm"]) / integ_c5["e_frac_kNmm"]
    e_tot_drift_pct = 100.0 * (integ_c6["e_tot_kNmm"] - integ_c5["e_tot_kNmm"]) / integ_c5["e_tot_kNmm"]
    int_h_drift_pct = 100.0 * (integ_c6["int_h_kN"] - integ_c5["int_h_kN"]) / integ_c5["int_h_kN"]

    if any(not (0.0 <= v <= 1.0) for v in d_c6.values()):
        raise RuntimeError("Phase field bounds [0, 1] violated")
    if any(v < 0.0 for v in h_c6.values()):
        raise RuntimeError("Negative transferred history H0 encountered")
    if nonuniform_pct <= 99.0 or abs(e_tot_drift_pct) > 2.0 or abs(int_h_drift_pct) >= 0.01:
        raise RuntimeError(
            f"Pre-build transfer audit failed: nonuniform={nonuniform_pct:.4f}%, "
            f"dE_tot={e_tot_drift_pct:.4f}%, dint_H={int_h_drift_pct:.6f}%"
        )

    # Materialize clean target directory
    pkg_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SOURCE_PATHS["frozen_uel"][0], pkg_dir / "f42_mixed_uel.for")
    write_lf_text(pkg_dir / "job_notifications.sh", SOURCE_PATHS["job_notifications_sh"][0].read_text(encoding="utf-8"))

    # Transferred CSV / INC files
    u_lines = ["node_id,u1,u2"] + [f"{n},{u_c6[n][0]:.17e},{u_c6[n][1]:.17e}" for n in range(1, N_PHYS_NODES + 1)]
    write_lf_text(pkg_dir / "nodal_displacements_initial.csv", "\n".join(u_lines) + "\n")

    d_lines = ["node_id,d"] + [f"{n},{d_c6[n]:.17e}" for n in range(1, N_PHYS_NODES + 1)]
    write_lf_text(pkg_dir / "nodal_phase_field_initial.csv", "\n".join(d_lines) + "\n")

    dlb_lines = ["element_id,d0_1,d0_2,d0_3,d0_4,h0_1,h0_2,h0_3,h0_4"]
    for eid in sorted(mesh_c6.elements.keys()):
        conn = mesh_c6.elements[eid]
        dlb_lines.append(
            f"{eid},{d_c6[conn[0]]:.17e},{d_c6[conn[1]]:.17e},{d_c6[conn[2]]:.17e},{d_c6[conn[3]]:.17e},"
            f"{h_c6[(eid, 1)]:.17e},{h_c6[(eid, 2)]:.17e},{h_c6[(eid, 3)]:.17e},{h_c6[(eid, 4)]:.17e}"
        )
    write_lf_text(pkg_dir / "d_lower_bounds.csv", "\n".join(dlb_lines) + "\n")

    active_lines = [f"{n}, 3, 3, {d_c6[n]:.17g}" for n in range(1, N_PHYS_NODES + 1)]
    write_lf_text(pkg_dir / "active_set_boundary_cards.inc", "\n".join(active_lines) + "\n")

    write_lf_text(pkg_dir / "initial_conditions_solution.inc", format_solution_inc(h_c6, sorted(mesh_c6.elements.keys())))

    # Five .inp decks at exact CP02 target displacement 0.0018653125442191958 mm + 3-layer UMATELEM SDV
    umatelem_block = format_umatelem_block(mesh_c6)
    write_lf_text(
        pkg_dir / f"{JOB_ID}.inp",
        patch_mech_or_main_deck(SOURCE_PATHS["c6_template_main_inp"][0], umatelem_block),
    )
    write_lf_text(
        pkg_dir / "F1642_MECHANICAL_DC.inp",
        patch_mech_or_main_deck(SOURCE_PATHS["c6_template_mech_dc_inp"][0], umatelem_block),
    )
    write_lf_text(
        pkg_dir / "F1642_ITER1_MECH.inp",
        patch_mech_or_main_deck(SOURCE_PATHS["c6_template_iter1_mech_inp"][0], umatelem_block),
    )
    write_lf_text(
        pkg_dir / "F1642_PHASE_DC.inp",
        build_phase_deck_from_template(SOURCE_PATHS["c6_template_phase_dc_inp"][0], u_c6, N_PHYS_NODES, umatelem_block),
    )
    write_lf_text(
        pkg_dir / "F1642_ITER1_PHASE.inp",
        build_phase_deck_from_template(SOURCE_PATHS["c6_template_iter1_phase_inp"][0], u_c6, N_PHYS_NODES, umatelem_block),
    )

    # Package-local remediated driver + smoke/datacheck/PBS
    local_driver_src = build_package_local_driver(SOURCE_PATHS["r12_driver_template"][0].read_text(encoding="utf-8"))
    write_lf_text(pkg_dir / "driver_f1642_cp02_c6_opt_c_coupled_pdas.py", local_driver_src)
    write_lf_text(pkg_dir / "smoke_import.py", build_smoke_import_py(u_c6[TIE_NODE_ID], d_c6[TIE_NODE_ID]))
    write_lf_text(pkg_dir / "run_datacheck.sh", build_run_datacheck_sh())
    write_lf_text(pkg_dir / f"submit_{JOB_ID}.pbs", build_pbs_script())

    # Deterministic PACKAGE_MANIFEST.json (ASCII-sorted file names + sort_keys=True)
    file_hashes_upper: Dict[str, Dict[str, Any]] = {}
    for p in sorted(pkg_dir.iterdir(), key=lambda item: item.name):
        if p.is_file() and p.name not in ("PACKAGE_MANIFEST.json", f"{JOB_ID}_AUTHORIZATION.json"):
            file_hashes_upper[p.name] = {"sha256": sha256_file(p), "size_bytes": p.stat().st_size}

    package_manifest = {
        "schema": 1,
        "package_id": "295_f1642_c6_cp02_held_load_opt_c_r1",
        "job_id": JOB_ID,
        "execution_status": "OFFLINE_PREPARED_ZERO_SOLVER_ZERO_DATACHECK_ZERO_PBS",
        "frozen_uel_sha256": FROZEN_UEL_CE8_SHA256,
        "shared_engines_modified": False,
        "frozen_uel_modified": False,
        "package_294_modified": False,
        "gap_f1640_10_status": "OPEN_PRESERVED_NO_FABRICATED_RECEIPT",
        "donor_source": {
            "checkpoint": "CP02 (1419499.mmaster02, P163-R3 Outer 235 converged)",
            "cutoff_time_uy_mm": TARGET_UY_MM,
            "target_uy_mm": TARGET_UY_MM,
            "forward_load_advance_mm": 0.0,
            "donor_reference_force_kN": CP02_DONOR_RF2_KN,
            "donor_reference_total_energy_kNmm": CP02_DONOR_ETOT_KNMM,
            "donor_reference_elastic_energy_kNmm": CP02_DONOR_EEL_KNMM,
            "donor_reference_fracture_energy_kNmm": CP02_DONOR_EFRAC_KNMM,
            "cp02_kkt_exact_free_solve_nodes": 0,
            "pdas_free_nodes_terminology_note_gap_f1640_diag_02": (
                "0 denotes the KKT exact-free-solve stationarity count (nodes moving when "
                "irreversibility bounds are released at fixed H); distinct from driver "
                "active-set bookkeeping counts (e.g. CP01 re_equilibration_summary.json "
                "pdas_free_nodes_count=11428 = 13278 - 1850 active)."
            ),
            "capacity_estimate_rf2_basis_note_gap_f1640_diag_03": (
                "In the 1426465 offline diagnostic, indicative RF2_est = 0.17077 kN was "
                "scaled from Outer-1 measured RF2 (0.180096 kN); scaling from CP02 donor "
                "RF2 (0.179443 kN) yields 0.17016 kN (0.36% basis difference)."
            ),
            "retired_donor_excluded": "1419566.mmaster02 (CP03, 195 free nodes)",
        },
        "receiver_mesh": {
            "name": "C6_15252",
            "elements_quad_u1_phase": N_PHYS_ELEMS,
            "elements_quad_u2_mech": N_PHYS_ELEMS,
            "elements_quad_cpe4_umatelem_companion": N_PHYS_ELEMS,
            "umatelem_element_id_range": [2 * N_PHYS_ELEMS + 1, 3 * N_PHYS_ELEMS],
            "physical_nodes": N_PHYS_NODES,
            "reference_point_id": 999999,
            "slit_pairs": 96,
        },
        "node_7685_selection": {
            "choice": "Option C (symmetric mean 0.5*(LOWER host 6437 + UPPER host 6551) at Node 7685 ONLY)",
            "mapper_basis_gap_f1640_diag_01": (
                "Single unmodified SpatialTransferMapper(nx=50) base map for all 15,558 non-tie "
                "nodes (value-identical to package 294 / PBS 1426465), overriding ONLY Node 7685 "
                "(0.04025, 0.050). Under nx=50 this yields 6,693 exceeding GPs (vs 6,700 under "
                "nx=120 in F1640-DEF due to 7 near-threshold GPs with |psi - H_0| <= 5.3568e-15 kN/mm^2)."
            ),
            "scientific_rationale": (
                "Clean single-variable sensitivity test vs PBS 1426465.mmaster02 (Option A) at "
                "identical CP02 donor and held uy=0.0018653125442191958 mm: cuts t0 psi_max from "
                "230.68 to 87.90 kN/mm^2 and E_tot drift from +0.8368% to +0.5058% to isolate "
                "whether asymmetric Node 7685 perturbation triggered the Outer-18..36 runaway or "
                "whether C6 still propagates at held CP02 load."
            ),
            "host_6437_lower_u_mm": [u_lower[0], u_lower[1]],
            "host_6437_lower_d": d_lower,
            "host_6551_upper_u_mm": [u_upper[0], u_upper[1]],
            "host_6551_upper_d": d_upper,
            "u_7685_mm": [u_c6[TIE_NODE_ID][0], u_c6[TIE_NODE_ID][1]],
            "d_7685": d_c6[TIE_NODE_ID],
        },
        "odb_sdv_upgrade_gap_f1640_exec_04": {
            "companion_elset": "UMATELEM",
            "companion_element_type": "CPE4",
            "companion_material": "COMPANION_UMAT",
            "user_material_constants": [210.0, 0.3, float(N_PHYS_ELEMS)],
            "depvar_count": 20,
            "element_output_card": "*Element Output, elset=UMATELEM -> SDV",
            "exported_sdvs_from_frozen_uel_umat": [
                "SDV1 (d)",
                "SDV2 (H)",
                "SDV14 (d)",
                "SDV15 (g(d))",
                "SDV16 (H)",
                "SDV17 (E_frac)",
                "SDV18 (E_elas)",
                "SDV19 (psi_f)",
                "SDV20 (psi_e)",
            ],
            "frozen_uel_unchanged": True,
        },
        "offline_t0_transfer_verification": {
            "nodes_mapped": len(node_map),
            "rejected_nodes": len(rejected_nodes),
            "slit_flank_violations": seam_violations,
            "d_min": min(d_c6.values()),
            "d_max": max(d_c6.values()),
            "h_min_kN_per_mm2": min(h_c6.values()),
            "h_max_kN_per_mm2": max(h_c6.values()),
            "nonuniform_h_elements": nonuniform_count,
            "nonuniform_h_pct": nonuniform_pct,
            "e_elas_kNmm": integ_c6["e_elas_kNmm"],
            "e_frac_kNmm": integ_c6["e_frac_kNmm"],
            "e_tot_kNmm": integ_c6["e_tot_kNmm"],
            "e_elas_drift_vs_cp02_pct": e_elas_drift_pct,
            "e_frac_drift_vs_cp02_pct": e_frac_drift_pct,
            "e_tot_drift_vs_cp02_pct": e_tot_drift_pct,
            "int_h_kN": integ_c6["int_h_kN"],
            "int_h_drift_vs_cp02_pct": int_h_drift_pct,
            "psi_max_kN_per_mm2": integ_c6["psi_max_MPa"],
            "psi_exceeding_h0_gp_count": exc_c6["exceed_count"],
            "d0_h0_pdas_free_nodes": kkt_c6["pdas_free_count"],
            "d0_h0_exact_free_solve_max_abs_dd": kkt_c6["exact_free_solve_max_abs_dd"],
            "map_stats": map_stats,
        },
        "predeclared_acceptance_thresholds": {
            "delta_d_max": 1.0e-5,
            "delta_u_mm_max": 1.0e-9,
            "delta_h_kN_per_mm2_max": 1.0e-4,
            "kkt_dual_max": 1.0e-6,
            "strict_all_outer_raw_healing_min": -1.0e-6,
            "abs_rf2_drift_vs_cp02_pct_max": 2.0,
            "abs_etot_drift_vs_cp02_pct_max": 2.0,
        },
        "explicit_differences_vs_294_1426465": {
            "1_node_7685_option_c": "Overrides ONLY Node 7685 (0.04025, 0.050) from Option A (LOWER 6437) to Option C symmetric mean 0.5*(6437 + 6551); all other 15,558 nodes and all 61,008 GP histories H0 are identical.",
            "2_umatelem_odb_sdv_output": "Adds 3rd layer zero-stress companion CPE4 overlay (UMATELEM IDs 30505..45756, COMPANION_UMAT, *Depvar 20) and *Element Output, elset=UMATELEM -> SDV across all 5 decks and driver._deck() to close GAP-F1640-EXEC-04.",
            "3_strict_all_outer_healing_gate": "Explicitly enforces strict all-outer raw healing >= -1e-6 (not Outer-140-only) per GAP-F1640-EXEC-02.",
            "4_isolated_package_and_job_ids": "Separate directory 295_f1642_c6_cp02_held_load_opt_c_r1, job ID F1642_C6_CP02_HELD_LOAD_OPT_C, remote_run_dir, and driver_f1642_cp02_c6_opt_c_coupled_pdas.py; package 294 untouched.",
            "5_unchanged_components": "Identical CP02 donor (1419499), held uy=0.0018653125442191958 mm (0.0 nm advance), frozen UEL CE8D5EDC, shared state-transfer engines, C6 15,252-element mesh, damped Picard PDAS controls (max_outer=140, --no-anderson), and 1 CPU / 16 GB / 8 h budget.",
        },
        "pinned_source_sha256": pinned_sources,
        "files": file_hashes_upper,
    }
    write_lf_text(pkg_dir / "PACKAGE_MANIFEST.json", json.dumps(package_manifest, indent=2, sort_keys=True) + "\n")

    # Schema-valid offline candidate authorization manifest (zero submissions; pending review + GAP-F1640-10)
    cmd = (
        'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 '
        f'-RemoteCommand "qsub -q entry_imfdfkmq {REMOTE_RUN_DIR}/submit_{JOB_ID}.pbs"'
    )
    cmd_canon = " ".join(cmd.split())
    cmd_sha = hashlib.sha256(cmd_canon.encode("utf-8")).hexdigest().lower()

    auth_files: Dict[str, str] = {}
    for p in sorted(pkg_dir.iterdir(), key=lambda item: item.name):
        if p.is_file() and p.name != f"{JOB_ID}_AUTHORIZATION.json":
            auth_files[p.name] = sha256_lower(p)

    auth_manifest = {
        "batch_name": "MODE1_F1642_CP02_C6_HELD_LOAD_OPT_C_R1",
        "adapter": "mode1-qualified-batch-v2",
        "scientific_scope": "MODE1",
        "technical_stage": "MODE1_BASELINE",
        "configuration": "MODE1_BASELINE",
        "execution_status": "OFFLINE_CANDIDATE_NOT_SUBMITTED",
        "max_submissions": 1,
        "hours_valid": 24,
        "automatic_retry": False,
        "remote_run_dir": REMOTE_RUN_DIR,
        "runtime_root": f"{REMOTE_RUN_DIR}/runtime",
        "files": auth_files,
        "scientific_predecessor_review": (
            "Offline candidate manifest prepared per validated review HND-METHODC-F1640-DIAG-20261207-001 "
            "(6844314B...); NOT authorized for datacheck or submission until F1642 package review approves "
            "AND GAP-F1640-10 is repaired or explicitly decided by the user."
        ),
        "jobs": [
            {
                "id": JOB_ID,
                "pbs": f"submit_{JOB_ID}.pbs",
                "command": cmd,
                "max_submissions": 1,
                "depends_on": [],
                "purpose": (
                    "F1642 controlled C5(CP02)->C6 held-load re-equilibration at uy=0.0018653125442191958 mm "
                    "(0.0 nm advance, Option C symmetric mean {6437, 6551} at Node 7685 only, nx=50 base map, "
                    "3-layer UMATELEM ODB SDV output, max_outer=140, 1 CPU serial, 16 GB, 8h, Anderson disabled)."
                ),
                "cpus": 1,
                "memory_gb": 16,
                "walltime_hours": 8,
                "queue": "entry_imfdfkmq",
                "execution": "single-rank serial",
                "input": "F1642_MECHANICAL_DC.inp",
                "datacheck": "F1642_MECHANICAL_DC.dat",
                "additional_datachecks": ["F1642_PHASE_DC.dat"],
                "command_sha256": cmd_sha,
            }
        ],
        "acceptance": {
            JOB_ID: (
                "Preserve Delta d <= 1e-5, Delta u <= 1e-9 mm, Delta H <= 1e-4 kN/mm^2, final KKT <= 1e-6, "
                "strict all-outer raw healing >= -1e-6, |Delta RF2| <= 2%, and |Delta E_tot| <= 2% vs CP02 "
                "(0.17944329 kN, 0.00022550061 kN*mm), with ODB UMATELEM SDV1/SDV14/SDV17/SDV18 verified."
            )
        },
    }
    write_lf_text(pkg_dir / f"{JOB_ID}_AUTHORIZATION.json", json.dumps(auth_manifest, indent=2, sort_keys=True) + "\n")

    dry_report = run_offline_dry_run_checks(pinned_sources, pkg_dir=pkg_dir, write_dry_run_report=write_dry_run_report)
    if write_md_report:
        md_path = REPO_ROOT / "docs/validation/METHOD_C_F1642_PACKAGE_BUILD_AND_DRY_RUN_REPORT.md"
        write_lf_text(md_path, build_markdown_report(package_manifest, dry_report, pkg_dir))
    return dry_report


def _load_driver_module_no_bytecode(driver_path: Path):
    prev_flag = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location("driver_f1642_cp02_c6_opt_c_coupled_pdas", str(driver_path))
        if spec is None or spec.loader is None:
            raise RuntimeError(f"Failed to load spec for {driver_path}")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.dont_write_bytecode = prev_flag


def run_offline_dry_run_checks(
    pinned_sources: Dict[str, str] | None = None,
    pkg_dir: Path = PKG_DIR,
    write_dry_run_report: bool = True,
) -> Dict[str, Any]:
    """Run bounded offline dry-run, schema, deck assembly, UMATELEM SDV, and notification checks."""
    if pinned_sources is None:
        pinned_sources = verify_pinned_sources()

    # 1. Verify frozen UEL & job_notifications copies + LF newlines + UMATELEM SDV in all 5 decks
    assert sha256_file(pkg_dir / "f42_mixed_uel.for") == FROZEN_UEL_CE8_SHA256
    assert sha256_file(pkg_dir / "job_notifications.sh") == "41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11"
    five_decks = (
        f"{JOB_ID}.inp",
        "F1642_MECHANICAL_DC.inp",
        "F1642_PHASE_DC.inp",
        "F1642_ITER1_MECH.inp",
        "F1642_ITER1_PHASE.inp",
    )
    for fname in (
        "job_notifications.sh",
        "run_datacheck.sh",
        f"submit_{JOB_ID}.pbs",
        *five_decks,
        "initial_conditions_solution.inc",
        "active_set_boundary_cards.inc",
    ):
        raw = (pkg_dir / fname).read_bytes()
        assert b"\r\n" not in raw, f"CRLF detected in {fname}"

    for deck_name in five_decks:
        dtxt = (pkg_dir / deck_name).read_text(encoding="utf-8")
        assert "*Element, type=CPE4, elset=UMATELEM" in dtxt, f"Missing UMATELEM in {deck_name}"
        assert "*Solid Section, elset=UMATELEM, material=COMPANION_UMAT" in dtxt
        assert "*Material, name=COMPANION_UMAT" in dtxt
        assert "210.0, 0.3, 15252.0" in dtxt
        assert "*Depvar\n20\n" in dtxt
        assert "*Element Output, elset=UMATELEM\nSDV\n" in dtxt
        assert "*Element Output, elset=MECH_QUADS" not in dtxt
        assert "0.0018703125" not in dtxt

    # 2. Import package-local driver (no __pycache__) and dry-run _deck() synthesis without solving
    f1642_drv = _load_driver_module_no_bytecode(pkg_dir / "driver_f1642_cp02_c6_opt_c_coupled_pdas.py")
    drv = f1642_drv.Package171R12C6PDASDriver(
        package=pkg_dir,
        output=pkg_dir / "_dryrun_tmp",
        extractor=SOURCE_PATHS["odb_endpoint_extractor"][0],
    )
    drv.load()
    assert abs(drv.target_uy - TARGET_UY_MM) <= 1.0e-15
    assert drv.target_uy == TARGET_UY_MM
    assert len(drv.mesh.elements) == N_PHYS_ELEMS
    assert len(drv.mesh.nodes) == N_PHYS_NODES
    assert len(drv.h0) == 61008

    mech_deck_txt = drv._deck(1, "mechanical", drv.d0, set(), drv.u0, drv.h0, drv.target_uy)
    phase_deck_txt = drv._deck(1, "phase", drv.d0, {100}, drv.u0, drv.h0, drv.target_uy)
    assert f"N_RP, 2, 2, {TARGET_UY_MM}" in mech_deck_txt
    assert "*Step, name=F1642_Step1_mechanical" in mech_deck_txt
    assert "*Step, name=F1642_Step1_phase" in phase_deck_txt
    assert "0.0018703125" not in mech_deck_txt and "0.0018703125" not in phase_deck_txt
    assert "initial_conditions_solution.inc" not in mech_deck_txt
    assert "*Initial Conditions, type=SOLUTION" in mech_deck_txt and "*Initial Conditions, type=SOLUTION" in phase_deck_txt
    for syn_txt in (mech_deck_txt, phase_deck_txt):
        assert "*Element, type=CPE4, elset=UMATELEM" in syn_txt
        assert "*Solid Section, elset=UMATELEM, material=COMPANION_UMAT" in syn_txt
        assert "*Element Output, elset=UMATELEM\nSDV\n" in syn_txt
        assert "*Element Output, elset=MECH_QUADS" not in syn_txt

    # 3. Execute smoke_import.py in subprocess with PYTHONDONTWRITEBYTECODE=1 (offline, zero solver)
    smoke_env = dict(os.environ)
    smoke_env["PYTHONDONTWRITEBYTECODE"] = "1"
    smoke_env["PYTHONPATH"] = (
        f"{REPO_ROOT}{os.pathsep}{smoke_env['PYTHONPATH']}"
        if smoke_env.get("PYTHONPATH")
        else str(REPO_ROOT)
    )
    smoke = subprocess.run(
        [sys.executable, "-B", str(pkg_dir / "smoke_import.py")],
        cwd=str(REPO_ROOT),
        env=smoke_env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert smoke.returncode == 0, f"smoke_import failed: {smoke.stderr}\n{smoke.stdout}"
    assert "F1642_SMOKE_IMPORT_PASS" in smoke.stdout

    # 4. Offline mode1_execution_gate.validate_manifest schema check (read-only, zero prepare/qsub)
    from scripts.hpc import mode1_execution_gate as gate

    if pkg_dir.resolve().is_relative_to((REPO_ROOT / "models/pandey_kumar_mode1").resolve()):
        batch, manifest_sha, files_map = gate.validate_manifest(pkg_dir / f"{JOB_ID}_AUTHORIZATION.json", REPO_ROOT)
        assert len(batch["jobs"]) == 1 and batch["jobs"][0]["id"] == JOB_ID
        assert batch["automatic_retry"] is False
        assert batch["max_submissions"] == 1
        assert files_map["f42_mixed_uel.for"].upper() == FROZEN_UEL_CE8_SHA256
    else:
        auth_obj = json.loads((pkg_dir / f"{JOB_ID}_AUTHORIZATION.json").read_text(encoding="utf-8"))
        manifest_sha = sha256_lower(pkg_dir / f"{JOB_ID}_AUTHORIZATION.json")
        assert len(auth_obj["jobs"]) == 1 and auth_obj["jobs"][0]["id"] == JOB_ID
        assert auth_obj["automatic_retry"] is False
        assert auth_obj["max_submissions"] == 1

    # 5. PBS & notification directive checks
    pbs_txt = (pkg_dir / f"submit_{JOB_ID}.pbs").read_text(encoding="utf-8")
    for required_tok in (
        f"#PBS -N {JOB_ID}",
        "#PBS -l select=1:ncpus=1:mem=16gb",
        "#PBS -l walltime=08:00:00",
        "#PBS -q entry_imfdfkmq",
        "#PBS -m abe",
        f"#PBS -M {NOTIFICATION_EMAIL}",
        "job_notifications.sh",
        "notification_load_config",
        "notification_install_terminal_trap",
        "notify_start",
        "driver_f1642_cp02_c6_opt_c_coupled_pdas.py",
        "--no-anderson",
        "--max-outer 140",
    ):
        assert required_tok in pbs_txt, f"Missing PBS directive/token: {required_tok}"

    pkg_manifest = json.loads((pkg_dir / "PACKAGE_MANIFEST.json").read_text(encoding="utf-8"))
    report = {
        "schema": 1,
        "validation_id": "F1642-OFFLINE-PACKAGE-BUILD-AND-DRYRUN-20261207",
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "package_dir": PKG_REL,
        "job_id": JOB_ID,
        "execution_status": "OFFLINE_VALIDATED_ZERO_SOLVER_ZERO_DATACHECK_ZERO_PBS",
        "solver_runs_executed": 0,
        "datachecks_executed": 0,
        "pbs_submissions": 0,
        "frozen_uel_modified": False,
        "shared_engines_modified": False,
        "package_294_modified": False,
        "gap_f1640_10_status": "OPEN_PRESERVED_NO_FABRICATED_RECEIPT",
        "donor_cutoff_and_held_load": pkg_manifest["donor_source"],
        "node_7685_selection": pkg_manifest["node_7685_selection"],
        "odb_sdv_upgrade_gap_f1640_exec_04": pkg_manifest["odb_sdv_upgrade_gap_f1640_exec_04"],
        "offline_t0_transfer_verification": pkg_manifest["offline_t0_transfer_verification"],
        "predeclared_acceptance_thresholds": pkg_manifest["predeclared_acceptance_thresholds"],
        "dry_run_checks": {
            "pinned_sources_verified": len(pinned_sources),
            "lf_newlines_verified": True,
            "driver_load_verified": True,
            "driver_deck_mech_phase_synthesis_verified": True,
            "umatelem_sdv_verified_all_decks": True,
            "smoke_import_returncode": smoke.returncode,
            "mode1_gate_schema_valid": True,
            "mode1_gate_manifest_sha256": manifest_sha,
            "pbs_dual_channel_directives_present": True,
            "untracked_c4_to_c5_absent_from_local_driver": True,
            "cp03_constants_absent_from_decks_and_local_driver": True,
        },
        "explicit_differences_vs_294_1426465": pkg_manifest["explicit_differences_vs_294_1426465"],
    }
    if write_dry_run_report:
        out_path = REPO_ROOT / "results/validation/method_c_f1642_package_dry_run_validation.json"
        write_lf_text(out_path, json.dumps(report, indent=2, sort_keys=True) + "\n")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Build and offline-validate F1642 (295, Option C) CP02->C6 package.")
    parser.add_argument(
        "--dry-run-only",
        action="store_true",
        help="Run dry-run/schema checks on existing package without rebuilding.",
    )
    args = parser.parse_args()
    report = run_offline_dry_run_checks() if args.dry_run_only else build_package()
    print(
        json.dumps(
            {
                "execution_status": report["execution_status"],
                "mode1_gate_manifest_sha256": report["dry_run_checks"]["mode1_gate_manifest_sha256"],
                "nodes_mapped": report["offline_t0_transfer_verification"]["nodes_mapped"],
                "e_tot_drift_vs_cp02_pct": round(
                    report["offline_t0_transfer_verification"]["e_tot_drift_vs_cp02_pct"], 6
                ),
                "psi_max_kN_per_mm2": round(report["offline_t0_transfer_verification"]["psi_max_kN_per_mm2"], 4),
                "psi_exceeding_h0_gp_count": report["offline_t0_transfer_verification"]["psi_exceeding_h0_gp_count"],
                "d0_h0_pdas_free_nodes": report["offline_t0_transfer_verification"]["d0_h0_pdas_free_nodes"],
                "d0_h0_exact_free_solve_max_abs_dd": report["offline_t0_transfer_verification"][
                    "d0_h0_exact_free_solve_max_abs_dd"
                ],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
