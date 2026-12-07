#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Offline F1640 (CP02 -> C6 Held-Load) Package Builder & Dry-Run Validator.

Builds the standalone candidate package at:
    models/pandey_kumar_mode1/294_f1640_c6_cp02_held_load_r1/

STRICT BOUNDARIES:
- ZERO Abaqus solver executions
- ZERO PBS / HPC submissions or qsub invocations
- ZERO edits to frozen UEL f42_mixed_uel.for (CE8D5EDC...)
- ZERO edits to shared state-transfer engines under scripts/state_transfer/
- Remediates GAP-C5C6-07 (untracked c4_to_c5 import and hardcoded CP03
  donor reference/load bindings) in the PACKAGE-LOCAL driver copy ONLY.
- Uses Option A (SpatialTransferMapper nx=50 default -> min(host_eid) LOWER 6437
  at Node 7685) as a reproducible controlled choice preserving single-host
  nodal mapping parity with P171-R12, NOT as proven optimal physics.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import math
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

# Pinned canonical sources (all git-tracked and verified clean-checkout compatible)
PKG_REL = "models/pandey_kumar_mode1/294_f1640_c6_cp02_held_load_r1"
PKG_DIR = REPO_ROOT / PKG_REL
JOB_ID = "M1_C6_CP02_HELD_LOAD_R1"
REMOTE_RUN_DIR = "/scratch9/pr21vyci/runs/mode1_f1640_c6_cp02_held_load_r1"
NOTIFICATION_EMAIL = "pr21vyci@mailserver.tu-freiberg.de"

TARGET_UY_MM = 0.0018653125442191958
CP02_DONOR_RF2_KN = 0.17944329015383154
CP02_DONOR_ETOT_KNMM = 0.0002255006134401627
CP02_DONOR_EEL_KNMM = 0.00016735882313260867
CP02_DONOR_EFRAC_KNMM = 5.814179030755405e-05

SLIT_Y_MM = 0.050
SLIT_A0_MM = 0.040

SOURCE_PATHS: Dict[str, Tuple[Path, str]] = {
    "frozen_uel": (
        REPO_ROOT / "models/pandey_kumar_mode1/171_c6_package171_r12_c3_0_adaptive_reequilibration/f42_mixed_uel.for",
        FROZEN_UEL_CE8_SHA256,
    ),
    "job_notifications_sh": (
        REPO_ROOT / "scripts/hpc/notifications/job_notifications.sh",
        "41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11",
    ),
    "c5_mesh_inp": (
        REPO_ROOT / "models/pandey_kumar_mode1/173_c5_same_mesh_corrected_control/P173_MECHANICAL_DC.inp",
        "2357A16B0FE73461B1B2F2F3D6273F62967ED7B4849896B35C79B1FA8926AF84",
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
    "c6_template_iter1_mech_inp": (
        REPO_ROOT / "models/pandey_kumar_mode1/171_c6_package171_r12_c3_0_adaptive_reequilibration/P171_ITER1_MECH.inp",
        "C5F81AE967685618756AD2C88974290F6F28ECFDE6F1AAE14C668A3AE996FAD4",
    ),
    "c6_template_iter1_phase_inp": (
        REPO_ROOT / "models/pandey_kumar_mode1/171_c6_package171_r12_c3_0_adaptive_reequilibration/P171_ITER1_PHASE.inp",
        "D797267315D441C8272BCB0241BF6720CD877D1B1B8F1827770708F946EE1C13",
    ),
    "cp02_u_csv": (
        REPO_ROOT / "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/nodal_displacements_initial.csv",
        "D7761BE149D26A65C2EBBE87C70C002635CE4F05A6E5E04686C04B45A0824BB4",
    ),
    "cp02_d_csv": (
        REPO_ROOT / "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/nodal_phase_field_initial.csv",
        "3B640A8B70DFB4D8C49D36ACDC3853AC3683A6155377ECE02C78DD7D1C0468CE",
    ),
    "cp02_h_inc": (
        REPO_ROOT / "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/initial_conditions_solution.inc",
        "0C9D7DF05CA1FCF2FD1A0EC850210A999FD91F0034981036285249CF75B23197",
    ),
    "r12_driver_template": (
        REPO_ROOT / "scripts/state_transfer/driver_package171_r12_c6_coupled_pdas.py",
        "17C064184A569019E7A2BC72B7880C7F3404B0A9E92C37B2D04F4BE3BAAC7166",
    ),
    "nodal_spatial_mapper": (
        REPO_ROOT / "scripts/state_transfer/c3_int_to_c4_spatial_mapping.py",
        "109B01623F2C24FE1B66C17F62812D575FEFB72AB700F8979B829B85D2DDBBD8",
    ),
    "isoparametric_gp_transfer": (
        REPO_ROOT / "scripts/state_transfer/isoparametric_gp_transfer.py",
        "6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1",
    ),
    "pdas_base_driver": (
        REPO_ROOT / "scripts/state_transfer/driver_package146_147_pdas_continuation.py",
        "9EDE833668340A41AD590CB2387F8CB72A6C9C63DE9DF6B2185A3CABD1B21265",
    ),
    "anderson_accelerator": (
        REPO_ROOT / "scripts/state_transfer/anderson_acceleration.py",
        "57D004E81F97B504FD185C22AF1EB1F9176A9BEFBB6D485B0D1056AE4A44A3EE",
    ),
    "odb_endpoint_extractor": (
        REPO_ROOT / "scripts/validation/extract_package148_iteration.py",
        "4EB4B445A6CC35650A6E3A14FA79B48FDF37B4AE1E27BDFC1499C751DF403CEC",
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


def build_package_local_driver(src_text: str) -> str:
    """
    Create the package-local remediated driver from driver_package171_r12_c6_coupled_pdas.py.

    Addresses GAP-C5C6-07 ONLY inside the package-local copy:
      1. Replace untracked c4_to_c5_spatial_mapping import with committed
         c3_int_to_c4_spatial_mapping.Mesh2D.
      2. Replace hardcoded CP03 donor reference constants and 0.0018703125 mm
         fallback load with fail-closed PACKAGE_MANIFEST.json lookups matching CP02.
      3. Bind master deck to M1_C6_CP02_HELD_LOAD_R1.inp and isolate step/job
         prefixes from 171-R12 / 1420429.
    """
    replacements: List[Tuple[str, str]] = [
        (
            "   - History mapped from accepted C5 Checkpoint 03 (Job 1419566.mmaster02, uy = 0.0018703125 mm)",
            "   - History mapped from stationary C5 Checkpoint 02 (Job 1419499.mmaster02, uy = 0.0018653125442191958 mm; F1640 package-local copy)",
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
            '        deck_path = self.package / "M1_C6_CP02_HELD_LOAD_R1.inp"\n'
            '        if not deck_path.is_file():\n'
            '            raise FileNotFoundError(f"Missing F1640 master deck: {deck_path}")',
        ),
        (
            '        target_source = manifest.get("donor_source", {})\n'
            '        self.target_uy = float(target_source.get("target_uy_mm", 0.0018703125442191958))\n'
            '        print(f"Loaded Package 171-R12: 15,252 quads, 15,559 nodes, target_uy = {self.target_uy:.10g} mm")',
            '        target_source = manifest.get("donor_source", {})\n'
            '        if "target_uy_mm" not in target_source:\n'
            '            raise KeyError("PACKAGE_MANIFEST.json missing donor_source.target_uy_mm (fail-closed F1640 guard)")\n'
            '        self.target_uy = float(target_source["target_uy_mm"])\n'
            '        if abs(self.target_uy - 0.0018653125442191958) > 1.0e-15:\n'
            '            raise ValueError(f"F1640 held-load mismatch: expected CP02 0.0018653125442191958 mm, got {self.target_uy}")\n'
            '        global DONOR_REFERENCE_FORCE_KN, DONOR_REFERENCE_TOTAL_ENERGY_KNMM\n'
            '        global DONOR_REFERENCE_ELASTIC_ENERGY_KNMM, DONOR_REFERENCE_FRACTURE_ENERGY_KNMM\n'
            '        DONOR_REFERENCE_FORCE_KN = float(target_source["donor_reference_force_kN"])\n'
            '        DONOR_REFERENCE_TOTAL_ENERGY_KNMM = float(target_source["donor_reference_total_energy_kNmm"])\n'
            '        DONOR_REFERENCE_ELASTIC_ENERGY_KNMM = float(target_source["donor_reference_elastic_energy_kNmm"])\n'
            '        DONOR_REFERENCE_FRACTURE_ENERGY_KNMM = float(target_source["donor_reference_fracture_energy_kNmm"])\n'
            '        print(f"Loaded Package F1640 (294): 15,252 quads, 15,559 nodes, target_uy = {self.target_uy:.10g} mm")',
        ),
        (
            '            f"*Step, name=C3_0_Step{step_idx}_{role}, nlgeom=NO, inc=1\\n",',
            '            f"*Step, name=F1640_Step{step_idx}_{role}, nlgeom=NO, inc=1\\n",',
        ),
        (
            '        step_name = f"C3_0_Step{step_idx}_{role}"',
            '        step_name = f"F1640_Step{step_idx}_{role}"',
        ),
        (
            '        job = f"M1_C6_P171_R12_{role.upper()}_O{outer:02d}"',
            '        job = f"M1_C6_CP02_R1_{role.upper()}_O{outer:02d}"',
        ),
    ]
    out = src_text
    for old, new in replacements:
        count = out.count(old)
        if count != 1:
            raise RuntimeError(f"Expected exact single match ({count}) for driver patch target:\n{old}")
        out = out.replace(old, new)
    if "c4_to_c5_spatial_mapping" in out or "0.0018703125442191958" in out or "0.17992419004440308" in out or "0.00022639903" in out:
        raise RuntimeError("Residual untracked import or CP03 constant detected in package-local driver")
    return out


def patch_mech_or_main_deck(template_path: Path) -> str:
    txt = template_path.read_text(encoding="utf-8")
    repls = [
        ("** Mode-I Method C Stage C3-0 Re-Equilibration on Candidate C6 Mesh", "** Mode-I Method C F1640 Held-Load Re-Equilibration on C6 Mesh (CP02 -> C6)"),
        ("** Prescribed Fixed Target: uy = 0.0018703125 mm", f"** Prescribed Fixed Target: uy = {TARGET_UY_MM:.16g} mm (CP02 held load)"),
        ("** Task: F1598 (Adaptive Remeshing)", "** Task: F1640 (Offline Candidate Preparation, 0.0 nm advance)"),
        ("N_RP, 2, 2, 0.0018703125442191958", f"N_RP, 2, 2, {TARGET_UY_MM:.17g}"),
        ("*Step, name=C3_0_REEQUILIBRATION,", "*Step, name=F1640_REEQUILIBRATION,"),
    ]
    for old, new in repls:
        if old in txt:
            txt = txt.replace(old, new)
    if "0.0018703125" in txt or "F1598" in txt:
        raise RuntimeError(f"Residual CP03/F1598 token in {template_path.name}")
    return txt


def build_phase_deck_from_template(
    template_path: Path,
    u_c6: Dict[int, Tuple[float, float]],
    num_nodes: int,
) -> str:
    lines = template_path.read_text(encoding="utf-8").splitlines()
    inc_idx = lines.index("*INCLUDE, INPUT=initial_conditions_solution.inc")
    active_idx = lines.index("*INCLUDE, INPUT=active_set_boundary_cards.inc")
    header_lines = lines[: inc_idx + 1]
    tail_lines = lines[active_idx:]
    step_lines = lines[inc_idx + 1 : inc_idx + 5]
    if step_lines[-1].strip() != "*Boundary":
        raise RuntimeError(f"Unexpected phase step header in {template_path.name}: {step_lines}")

    header_txt = "\n".join(header_lines)
    header_txt = header_txt.replace(
        "** Mode-I Method C Stage C3-0 Re-Equilibration on Candidate C6 Mesh",
        "** Mode-I Method C F1640 Held-Load Re-Equilibration on C6 Mesh (CP02 -> C6)",
    ).replace(
        "** Prescribed Fixed Target: uy = 0.0018703125 mm",
        f"** Prescribed Fixed Target: uy = {TARGET_UY_MM:.16g} mm (CP02 held load)",
    ).replace(
        "** Task: F1598 (Adaptive Remeshing)",
        "** Task: F1640 (Offline Candidate Preparation, 0.0 nm advance)",
    )
    if "0.0018703125" in header_txt or "F1598" in header_txt:
        raise RuntimeError(f"Residual CP03/F1598 token in phase header {template_path.name}")

    bc_lines: List[str] = []
    for nid in range(1, num_nodes + 1):
        ux, uy = u_c6[nid]
        bc_lines.append(f"{nid}, 1, 1, {ux:.17g}")
        bc_lines.append(f"{nid}, 2, 2, {uy:.17g}")

    return "\n".join([header_txt] + step_lines + bc_lines + tail_lines) + "\n"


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


def build_smoke_import_py() -> str:
    return '''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Non-solving offline/remote preflight smoke test for F1640 (294) PDAS driver:
- Imports package-local remediated driver_f1640_cp02_c6_coupled_pdas.py
- Verifies zero reliance on untracked c4_to_c5_spatial_mapping.py
- Executes driver.load() on the package directory
- Asserts 15,252 elements, 15,559 nodes, 61,008 GP histories, and CP02 held uy
"""

import sys
from pathlib import Path

cur_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(cur_dir))
if (cur_dir / "runtime").is_dir():
    sys.path.insert(0, str(cur_dir / "runtime"))
if len(cur_dir.parents) >= 3 and (cur_dir.parents[2] / "scripts").is_dir():
    sys.path.insert(0, str(cur_dir.parents[2]))

import driver_f1640_cp02_c6_coupled_pdas as f1640_drv

driver = f1640_drv.Package171R12C6PDASDriver(
    package=cur_dir,
    output=cur_dir / "smoke_out",
    extractor=cur_dir / "smoke_import.py",
)
driver.load()
assert len(driver.mesh.elements) == 15252, f"Expected 15252 elements, got {len(driver.mesh.elements)}"
assert len(driver.mesh.nodes) == 15559, f"Expected 15559 nodes, got {len(driver.mesh.nodes)}"
assert len(driver.u0) == 15559
assert len(driver.d0) == 15559
assert len(driver.h0) == 61008, f"Expected 61008 GPs, got {len(driver.h0)}"
assert abs(driver.target_uy - 0.0018653125442191958) <= 1.0e-15
assert abs(f1640_drv.DONOR_REFERENCE_FORCE_KN - 0.17944329015383154) <= 1.0e-12
assert abs(f1640_drv.DONOR_REFERENCE_TOTAL_ENERGY_KNMM - 0.0002255006134401627) <= 1.0e-12
assert "c4_to_c5_spatial_mapping" not in sys.modules
print("F1640_SMOKE_IMPORT_PASS")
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

for dc_name in F1640_MECHANICAL_DC F1640_PHASE_DC F1640_ITER1_MECH F1640_ITER1_PHASE; do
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
PYTHONPATH="${{RUN_DIR}}:${{repo}}:${{PYTHONPATH:-}}" python3 "${{RUN_DIR}}/driver_f1640_cp02_c6_coupled_pdas.py" \\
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

echo "F1640 C5(CP02)->C6 Held-Load Re-equilibration finished with exit code: ${{EXIT_CODE}}"
exit ${{EXIT_CODE}}
"""


def build_package(pkg_dir: Path = PKG_DIR, write_dry_run_report: bool = True) -> Dict[str, Any]:
    pinned_sources = verify_pinned_sources()

    mesh_c5 = Mesh2D.from_inp(SOURCE_PATHS["c5_mesh_inp"][0], name="C5_12996", max_physical_node=13278)
    mesh_c6 = Mesh2D.from_inp(SOURCE_PATHS["c6_template_main_inp"][0], name="C6_15252", max_physical_node=15559)

    u_cp02 = load_csv_displacements(SOURCE_PATHS["cp02_u_csv"][0])
    d_cp02 = load_csv_damage(SOURCE_PATHS["cp02_d_csv"][0])
    h_cp02 = parse_solution_inc(SOURCE_PATHS["cp02_h_inc"][0])

    # Option A reproducible choice: shared SpatialTransferMapper default nx=50 -> min(host_eid) LOWER 6437 at Node 7685
    mapper = SpatialTransferMapper(mesh_c5, mesh_c6)
    node_map, map_stats, rejected_nodes = mapper.build_node_transfer_map()
    if rejected_nodes or len(node_map) != 15559:
        raise RuntimeError(f"Nodal mapping coverage failure: mapped={len(node_map)}, rejected={len(rejected_nodes)}")
    if node_map[7685]["host_eid"] != 6437:
        raise RuntimeError(f"Option A invariant failed: expected Node 7685 host_eid=6437, got {node_map[7685]['host_eid']}")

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
    u_lines = ["node_id,u1,u2"] + [f"{n},{u_c6[n][0]:.17e},{u_c6[n][1]:.17e}" for n in range(1, 15560)]
    write_lf_text(pkg_dir / "nodal_displacements_initial.csv", "\n".join(u_lines) + "\n")

    d_lines = ["node_id,d"] + [f"{n},{d_c6[n]:.17e}" for n in range(1, 15560)]
    write_lf_text(pkg_dir / "nodal_phase_field_initial.csv", "\n".join(d_lines) + "\n")

    dlb_lines = ["element_id,d0_1,d0_2,d0_3,d0_4,h0_1,h0_2,h0_3,h0_4"]
    for eid in sorted(mesh_c6.elements.keys()):
        conn = mesh_c6.elements[eid]
        dlb_lines.append(
            f"{eid},{d_c6[conn[0]]:.17e},{d_c6[conn[1]]:.17e},{d_c6[conn[2]]:.17e},{d_c6[conn[3]]:.17e},"
            f"{h_c6[(eid, 1)]:.17e},{h_c6[(eid, 2)]:.17e},{h_c6[(eid, 3)]:.17e},{h_c6[(eid, 4)]:.17e}"
        )
    write_lf_text(pkg_dir / "d_lower_bounds.csv", "\n".join(dlb_lines) + "\n")

    active_lines = [f"{n}, 3, 3, {d_c6[n]:.17g}" for n in range(1, 15560)]
    write_lf_text(pkg_dir / "active_set_boundary_cards.inc", "\n".join(active_lines) + "\n")

    write_lf_text(pkg_dir / "initial_conditions_solution.inc", format_solution_inc(h_c6, sorted(mesh_c6.elements.keys())))

    # Five .inp decks at exact CP02 target displacement 0.0018653125442191958 mm
    write_lf_text(pkg_dir / "M1_C6_CP02_HELD_LOAD_R1.inp", patch_mech_or_main_deck(SOURCE_PATHS["c6_template_main_inp"][0]))
    write_lf_text(pkg_dir / "F1640_MECHANICAL_DC.inp", patch_mech_or_main_deck(SOURCE_PATHS["c6_template_mech_dc_inp"][0]))
    write_lf_text(pkg_dir / "F1640_ITER1_MECH.inp", patch_mech_or_main_deck(SOURCE_PATHS["c6_template_iter1_mech_inp"][0]))
    write_lf_text(pkg_dir / "F1640_PHASE_DC.inp", build_phase_deck_from_template(SOURCE_PATHS["c6_template_phase_dc_inp"][0], u_c6, 15559))
    write_lf_text(pkg_dir / "F1640_ITER1_PHASE.inp", build_phase_deck_from_template(SOURCE_PATHS["c6_template_iter1_phase_inp"][0], u_c6, 15559))

    # Package-local remediated driver + smoke/datacheck/PBS
    local_driver_src = build_package_local_driver(SOURCE_PATHS["r12_driver_template"][0].read_text(encoding="utf-8"))
    write_lf_text(pkg_dir / "driver_f1640_cp02_c6_coupled_pdas.py", local_driver_src)
    write_lf_text(pkg_dir / "smoke_import.py", build_smoke_import_py())
    write_lf_text(pkg_dir / "run_datacheck.sh", build_run_datacheck_sh())
    write_lf_text(pkg_dir / f"submit_{JOB_ID}.pbs", build_pbs_script())

    # First write PACKAGE_MANIFEST.json without self-reference, then add lower hashes into AUTHORIZATION manifest.
    # Sort strictly by p.name (exact ASCII/Unicode codepoint order) and sort_keys=True so Windows/Linux rebuilds match byte-for-byte.
    file_hashes_upper: Dict[str, Dict[str, Any]] = {}
    for p in sorted(pkg_dir.iterdir(), key=lambda item: item.name):
        if p.is_file() and p.name not in ("PACKAGE_MANIFEST.json", f"{JOB_ID}_AUTHORIZATION.json"):
            file_hashes_upper[p.name] = {"sha256": sha256_file(p), "size_bytes": p.stat().st_size}

    package_manifest = {
        "schema": 1,
        "package_id": "294_f1640_c6_cp02_held_load_r1",
        "job_id": JOB_ID,
        "execution_status": "OFFLINE_PREPARED_ZERO_SOLVER_ZERO_PBS",
        "frozen_uel_sha256": FROZEN_UEL_CE8_SHA256,
        "shared_engines_modified": False,
        "frozen_uel_modified": False,
        "donor_source": {
            "checkpoint": "CP02 (1419499.mmaster02, P163-R3 Outer 235 converged)",
            "cutoff_time_uy_mm": TARGET_UY_MM,
            "target_uy_mm": TARGET_UY_MM,
            "forward_load_advance_mm": 0.0,
            "donor_reference_force_kN": CP02_DONOR_RF2_KN,
            "donor_reference_total_energy_kNmm": CP02_DONOR_ETOT_KNMM,
            "donor_reference_elastic_energy_kNmm": CP02_DONOR_EEL_KNMM,
            "donor_reference_fracture_energy_kNmm": CP02_DONOR_EFRAC_KNMM,
            "cp02_pdas_free_nodes": 0,
            "retired_donor_excluded": "1419566.mmaster02 (CP03, 195 free nodes)",
        },
        "receiver_mesh": {
            "name": "C6_15252",
            "elements_quad": 15252,
            "physical_nodes": 15559,
            "reference_point_id": 999999,
            "slit_pairs": 96,
        },
        "node_7685_selection": {
            "choice": "Option A (min host_eid -> LOWER elem 6437 via unmodified SpatialTransferMapper nx=50 default)",
            "scientific_rationale": "Controlled reproducible choice preserving single-host nodal mapping parity with historical P171-R12; NOT claimed optimal physics. Options B and C remain preserved in method_c_f1640_fixed_load_test_definition.json.",
            "u_7685_mm": [u_c6[7685][0], u_c6[7685][1]],
            "d_7685": d_c6[7685],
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
            "e_tot_drift_vs_cp02_pct": e_tot_drift_pct,
            "int_h_kN": integ_c6["int_h_kN"],
            "int_h_drift_vs_cp02_pct": int_h_drift_pct,
            "psi_max_kN_per_mm2": integ_c6["psi_max_MPa"],
            "psi_exceeding_h0_gp_count": exc_c6["exceed_count"],
            "d0_h0_pdas_free_nodes": kkt_c6["pdas_free_count"],
            "d0_h0_exact_free_solve_max_abs_dd": kkt_c6["exact_free_solve_max_abs_dd"],
            "map_stats": map_stats,
        },
        "gap_c5c6_07_package_local_remediation": {
            "remediated_in_package_local_copy_only": "driver_f1640_cp02_c6_coupled_pdas.py",
            "shared_driver_untouched_sha256": pinned_sources["r12_driver_template"],
            "untracked_import_replaced": "c4_to_c5_spatial_mapping -> scripts.state_transfer.c3_int_to_c4_spatial_mapping.Mesh2D (109B0162...)",
            "cp03_constants_replaced": "DONOR_REFERENCE_* and target_uy_mm fail-closed from PACKAGE_MANIFEST.json matching CP02 (0.17944329 kN, 0.0002255006 kN*mm, 0.0018653125442191958 mm)",
            "thresholds_preserved": True,
        },
        "explicit_differences_vs_1420429_baseline": {
            "1_donor_and_load": "CP02 (1419499, stationary 0 free nodes, uy=0.0018653125442191958 mm, 0.0 nm advance) replaces retired CP03 (1419566, 195 free nodes, uy=0.0018703125442191958 mm).",
            "2_transferred_ic_and_c6_decks": "nodal_displacements_initial.csv, nodal_phase_field_initial.csv, d_lower_bounds.csv, active_set_boundary_cards.inc, initial_conditions_solution.inc, and all 5 .inp decks updated to CP02 state and held load uy=0.0018653125442191958 mm.",
            "3_package_local_driver_and_gap_c5c6_07": "Replaces 1420429 runtime shared driver_package171_r12_c6_coupled_pdas.py (17C06418..., untracked c4_to_c5 import + CP03 globals/deck names) with package-local driver_f1640_cp02_c6_coupled_pdas.py importing committed c3_int_to_c4_spatial_mapping (109B0162...), binding CP02 refs from PACKAGE_MANIFEST.json, and driving F1640_* / M1_C6_CP02_R1_* jobs.",
            "4_package_dir_and_pbs_runner": "Distinct directory 294_f1640_c6_cp02_held_load_r1, remote_run_dir, smoke_import.py, run_datacheck.sh, and submit_M1_C6_CP02_HELD_LOAD_R1.pbs invoking package-local driver with explicit --no-anderson.",
            "5_unchanged_components": "Frozen UEL f42_mixed_uel.for (CE8D5EDC...), isoparametric_gp_transfer.py, driver_package146_147_pdas_continuation.py, anderson_acceleration.py, extract_package148_iteration.py, C6 15,252-element mesh topology, damped Picard PDAS controls (0.50->0.85 / 1.00->0.85, max_outer=140), and predeclared thresholds remain identical.",
        },
        "pinned_source_sha256": pinned_sources,
        "files": file_hashes_upper,
    }
    write_lf_text(pkg_dir / "PACKAGE_MANIFEST.json", json.dumps(package_manifest, indent=2, sort_keys=True) + "\n")

    # Build schema-valid candidate execution manifest (zero submissions; datachecks pending reviewed authorization)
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
        "batch_name": "MODE1_F1640_CP02_C6_HELD_LOAD_R1",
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
        "scientific_predecessor_review": "Offline candidate manifest prepared per validated review HND-METHODC-F1640-DEF-20261207-001 (8c3a33eea); pending reviewed execution qualification and datachecks.",
        "jobs": [
            {
                "id": JOB_ID,
                "pbs": f"submit_{JOB_ID}.pbs",
                "command": cmd,
                "max_submissions": 1,
                "depends_on": [],
                "purpose": "F1640 controlled C5(CP02)->C6 held-load re-equilibration at uy=0.0018653125442191958 mm (0.0 nm advance, Option A node 7685, max_outer=140, 1 CPU serial, 16 GB, 8h, Anderson disabled).",
                "cpus": 1,
                "memory_gb": 16,
                "walltime_hours": 8,
                "queue": "entry_imfdfkmq",
                "execution": "single-rank serial",
                "input": "F1640_MECHANICAL_DC.inp",
                "datacheck": "F1640_MECHANICAL_DC.dat",
                "additional_datachecks": ["F1640_PHASE_DC.dat"],
                "command_sha256": cmd_sha,
            }
        ],
        "acceptance": {
            JOB_ID: "Preserve Delta d <= 1e-5, Delta u <= 1e-9 mm, Delta H <= 1e-4 kN/mm^2, final KKT <= 1e-6, zero healing >= -1e-6, |Delta RF2| <= 2%, and |Delta E_tot| <= 2% vs CP02 (0.17944329 kN, 0.00022550061 kN*mm)."
        },
    }
    write_lf_text(pkg_dir / f"{JOB_ID}_AUTHORIZATION.json", json.dumps(auth_manifest, indent=2, sort_keys=True) + "\n")
    return run_offline_dry_run_checks(pinned_sources, pkg_dir=pkg_dir, write_dry_run_report=write_dry_run_report)


def run_offline_dry_run_checks(
    pinned_sources: Dict[str, str] | None = None,
    pkg_dir: Path = PKG_DIR,
    write_dry_run_report: bool = True,
) -> Dict[str, Any]:
    """Run bounded offline dry-run, schema, deck assembly, and notification checks."""
    if pinned_sources is None:
        pinned_sources = verify_pinned_sources()

    # 1. Verify frozen UEL & job_notifications copies + LF newlines
    assert sha256_file(pkg_dir / "f42_mixed_uel.for") == FROZEN_UEL_CE8_SHA256
    assert sha256_file(pkg_dir / "job_notifications.sh") == "41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11"
    for fname in (
        "job_notifications.sh",
        "run_datacheck.sh",
        f"submit_{JOB_ID}.pbs",
        "F1640_MECHANICAL_DC.inp",
        "F1640_PHASE_DC.inp",
        "F1640_ITER1_MECH.inp",
        "F1640_ITER1_PHASE.inp",
        f"{JOB_ID}.inp",
        "initial_conditions_solution.inc",
        "active_set_boundary_cards.inc",
    ):
        raw = (pkg_dir / fname).read_bytes()
        assert b"\r\n" not in raw, f"CRLF detected in {fname}"

    # 2. Import package-local driver and dry-run _deck() synthesis for mech + phase without solving
    if str(pkg_dir) not in sys.path:
        sys.path.insert(0, str(pkg_dir))
    import driver_f1640_cp02_c6_coupled_pdas as f1640_drv

    drv = f1640_drv.Package171R12C6PDASDriver(
        package=pkg_dir,
        output=pkg_dir / "_dryrun_tmp",
        extractor=SOURCE_PATHS["odb_endpoint_extractor"][0],
    )
    drv.load()
    assert abs(drv.target_uy - TARGET_UY_MM) <= 1.0e-15
    assert drv.target_uy == TARGET_UY_MM
    assert len(drv.mesh.elements) == 15252
    assert len(drv.mesh.nodes) == 15559
    assert len(drv.h0) == 61008

    mech_deck_txt = drv._deck(1, "mechanical", drv.d0, set(), drv.u0, drv.h0, drv.target_uy)
    phase_deck_txt = drv._deck(1, "phase", drv.d0, {100}, drv.u0, drv.h0, drv.target_uy)
    assert f"N_RP, 2, 2, {TARGET_UY_MM}" in mech_deck_txt
    assert "*Step, name=F1640_Step1_mechanical" in mech_deck_txt
    assert "*Step, name=F1640_Step1_phase" in phase_deck_txt
    assert "0.0018703125" not in mech_deck_txt and "0.0018703125" not in phase_deck_txt
    assert "initial_conditions_solution.inc" not in mech_deck_txt  # driver inlines dynamic SOLUTION IC
    assert "*Initial Conditions, type=SOLUTION" in mech_deck_txt and "*Initial Conditions, type=SOLUTION" in phase_deck_txt

    # 3. Execute smoke_import.py in subprocess (offline, zero solver)
    smoke_env = dict(os.environ)
    smoke_env["PYTHONPATH"] = (
        f"{REPO_ROOT}{os.pathsep}{smoke_env['PYTHONPATH']}"
        if smoke_env.get("PYTHONPATH")
        else str(REPO_ROOT)
    )
    smoke = subprocess.run(
        [sys.executable, str(pkg_dir / "smoke_import.py")],
        cwd=str(REPO_ROOT),
        env=smoke_env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert smoke.returncode == 0, f"smoke_import failed: {smoke.stderr}\n{smoke.stdout}"
    assert "F1640_SMOKE_IMPORT_PASS" in smoke.stdout

    # 4. Offline mode1_execution_gate.validate_manifest schema check (read-only, zero prepare/qsub)
    from scripts.hpc import mode1_execution_gate as gate

    if pkg_dir.resolve().is_relative_to((REPO_ROOT / "models/pandey_kumar_mode1").resolve()):
        batch, manifest_sha, files_map = gate.validate_manifest(pkg_dir / f"{JOB_ID}_AUTHORIZATION.json", REPO_ROOT)
        assert len(batch["jobs"]) == 1 and batch["jobs"][0]["id"] == JOB_ID
        assert batch["automatic_retry"] is False
        assert files_map["f42_mixed_uel.for"].upper() == FROZEN_UEL_CE8_SHA256
    else:
        auth_obj = json.loads((pkg_dir / f"{JOB_ID}_AUTHORIZATION.json").read_text(encoding="utf-8"))
        manifest_sha = sha256_lower(pkg_dir / f"{JOB_ID}_AUTHORIZATION.json")
        assert len(auth_obj["jobs"]) == 1 and auth_obj["jobs"][0]["id"] == JOB_ID
        assert auth_obj["automatic_retry"] is False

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
        "driver_f1640_cp02_c6_coupled_pdas.py",
        "--no-anderson",
        "--max-outer 140",
    ):
        assert required_tok in pbs_txt, f"Missing PBS directive/token: {required_tok}"

    pkg_manifest = json.loads((pkg_dir / "PACKAGE_MANIFEST.json").read_text(encoding="utf-8"))
    report = {
        "schema": 1,
        "validation_id": "F1640-OFFLINE-PACKAGE-BUILD-AND-DRYRUN-20261207",
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "package_dir": PKG_REL,
        "execution_status": "OFFLINE_VALIDATED_ZERO_SOLVER_ZERO_PBS",
        "solver_runs_executed": 0,
        "pbs_submissions": 0,
        "frozen_uel_modified": False,
        "shared_engines_modified": False,
        "donor_cutoff_and_held_load": pkg_manifest["donor_source"],
        "node_7685_selection": pkg_manifest["node_7685_selection"],
        "offline_t0_transfer_verification": pkg_manifest["offline_t0_transfer_verification"],
        "dry_run_checks": {
            "pinned_sources_verified": len(pinned_sources),
            "lf_newlines_verified": True,
            "driver_load_verified": True,
            "driver_deck_mech_phase_synthesis_verified": True,
            "smoke_import_returncode": smoke.returncode,
            "mode1_gate_schema_valid": True,
            "mode1_gate_manifest_sha256": manifest_sha,
            "pbs_dual_channel_directives_present": True,
            "untracked_c4_to_c5_absent_from_local_driver": True,
            "cp03_constants_absent_from_decks_and_local_driver": True,
        },
        "explicit_differences_vs_1420429": pkg_manifest["explicit_differences_vs_1420429_baseline"],
    }
    if write_dry_run_report:
        out_path = REPO_ROOT / "results/validation/method_c_f1640_package_dry_run_validation.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Build and offline-validate F1640 (294) CP02->C6 package.")
    parser.add_argument("--dry-run-only", action="store_true", help="Run dry-run/schema checks on existing package without rebuilding.")
    args = parser.parse_args()
    report = run_offline_dry_run_checks() if args.dry_run_only else build_package()
    print(json.dumps({
        "execution_status": report["execution_status"],
        "mode1_gate_manifest_sha256": report["dry_run_checks"]["mode1_gate_manifest_sha256"],
        "nodes_mapped": report["offline_t0_transfer_verification"]["nodes_mapped"],
        "psi_exceeding_h0_gp_count": report["offline_t0_transfer_verification"]["psi_exceeding_h0_gp_count"],
        "d0_h0_pdas_free_nodes": report["offline_t0_transfer_verification"]["d0_h0_pdas_free_nodes"],
    }, indent=2))


if __name__ == "__main__":
    main()
