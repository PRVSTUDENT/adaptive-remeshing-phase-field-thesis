"""Build bounded native execution packages for Case 1, Case 2, and Case 4.

Case 1 & Case 2 historical cluster ODBs (PK_F1769_C1_DONOR.odb, PK_F1735_CASE_2_FRAC.odb,
etc.) requested `*NODE OUTPUT, NSET=N_RP / U, RF` only (only node 999999 in U; full-field
nodal displacement U is UNAVAILABLE in existing cluster storage). Therefore, per owner
directive, Case 1 and Case 2 execute exact fresh C00 donor-generation jobs first with
full-field `*NODE OUTPUT / U` and `*ELEMENT OUTPUT / S, MISESERI, MISESAVG, EVOL, SDV`,
reusing frozen CE8D5EDC and canonical 2,906-element coarse meshes under
LEVEL1_DIAGNOSTIC_ONLY__NOT_STRICT_QUALIFICATION.

Case 4 extends the F1721 committed-state coupling pilot (2ECEB8B3) on F1852-adapted
PK_F1720_ADAPTED_PHYS (13,163 elements) from truncated uy=0.00580 mm to uy=0.00850 mm
toward h3-h4 ligament failure, alongside authentic F1852 raw-GP signal certification
and isolated DEF-04 candidate f42_mixed_uel_committed_obstacle_exp_v2.for (48F8CED3).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import sys
from typing import Any, Dict, Tuple

REPO_ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent

for _p in (str(REPO_ROOT), str(HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import shared_benchmark_adapters as sba  # noqa: E402
from scripts.remeshing import generalized_2d_adaptive_framework_driver_selection_f1852 as f1852  # noqa: E402

FROZEN_UEL_REL = "models/pandey_kumar_mode1/327_c3_b45k_riks_prep/f42_mixed_uel.for"
F1721_UEL_REL = "models/pandey_kumar_mode1/214_f1720_adapted_mesh/f1721_proposed_staggered_coupling_uel.for"
NOTIF_SH_REL = "scripts/hpc/notifications/job_notifications.sh"
GUARD_PY_REL = "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/n2_execution_guard.py"


def sha256_file_lower(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().lower()


def sha256_str_lower(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest().lower()


def emit_c00_donor_deck_from_coarse(base_job1_inp: Path, out_inp: Path, case_label: str) -> Dict[str, Any]:
    """Preserve canonical 2,906-element coarse geometry/properties and attach full-field Step-1/2 outputs."""
    lines = base_job1_inp.read_text(encoding="utf-8").splitlines()
    step_idx = None
    for idx, line in enumerate(lines):
        if line.strip().upper().startswith("*STEP"):
            step_idx = idx
            break
    if step_idx is None:
        raise RuntimeError(f"Could not locate *STEP in {base_job1_inp}")

    # Trim trailing comment divider right above first *STEP if present
    while step_idx > 0 and lines[step_idx - 1].strip().startswith("**"):
        step_idx -= 1

    header = lines[:step_idx]
    steps = [
        "** ----------------------------------------------------------",
        f"** STEP 1: Pre-Critical Loading to u2 = 0.0050 mm ({case_label} Fresh C00 Donor)",
        "** Full-field *NODE OUTPUT U enabled for authentic C00->C01 transfer",
        "** ----------------------------------------------------------",
        "*STEP, NAME=Step-1, NLGEOM=NO, INC=1000",
        "*STATIC",
        "0.05, 1.0, 1.0e-7, 0.05",
        "*BOUNDARY",
        "N_BOTTOM, 2, 2, 0.0",
        "N_PIN, 1, 1, 0.0",
        "N_TOP, 1, 1, 0.0",
        "N_RP, 1, 1, 0.0",
        "N_RP, 2, 2, 0.0050",
        "*RESTART, WRITE, FREQUENCY=10",
        "*OUTPUT, FIELD, FREQUENCY=5",
        "*NODE OUTPUT",
        "U",
        "*NODE OUTPUT, NSET=N_RP",
        "U, RF",
        "*NODE OUTPUT, NSET=N_BOTTOM",
        "RF",
        "*ELEMENT OUTPUT, ELSET=umatelem",
        "MISESERI, MISESAVG, S, EVOL, SDV",
        "*NODE PRINT, FREQ=1, NSET=N_RP",
        "U2, RF2",
        "*END STEP",
        "** ----------------------------------------------------------",
        f"** STEP 2: Forward Propagation to u2 = 0.0100 mm ({case_label} Fresh C00 Donor)",
        "** Full-field *NODE OUTPUT U + *ELEMENT OUTPUT S,MISESERI,EVOL,SDV (freq=5)",
        "** ----------------------------------------------------------",
        "*STEP, NAME=Step-2, NLGEOM=NO, INC=2000",
        "*STATIC",
        "0.002, 1.0, 1.0e-8, 0.002",
        "*BOUNDARY",
        "N_RP, 2, 2, 0.0100",
        "*RESTART, WRITE, FREQUENCY=25",
        "*OUTPUT, FIELD, FREQUENCY=5",
        "*NODE OUTPUT",
        "U",
        "*NODE OUTPUT, NSET=N_RP",
        "U, RF",
        "*NODE OUTPUT, NSET=N_BOTTOM",
        "RF",
        "*ELEMENT OUTPUT, ELSET=umatelem",
        "MISESERI, MISESAVG, S, EVOL, SDV",
        "*NODE PRINT, FREQ=1, NSET=N_RP",
        "U2, RF2",
        "*END STEP",
    ]
    out_inp.parent.mkdir(parents=True, exist_ok=True)
    out_inp.write_bytes(("\n".join(header + steps) + "\n").encode("utf-8"))
    mesh = sba.load_physical_mesh(out_inp)
    return {"n_nodes": len(mesh["nodes"]), "n_quads": len(mesh["quads"]), "n_tris": len(mesh["tris"]), "n_phys": len(mesh["quads"]) + len(mesh["tris"])}


def write_watchdog_pbs(
    pbs_path: Path,
    job_name: str,
    run_dir: str,
    inp_name: str,
    uel_name: str,
    walltime_hours: int,
    reservation_id: str,
    datacheck: bool,
) -> str:
    dc_flag = "datacheck " if datacheck else ""
    inact_s = 3600 if datacheck else 7200
    wall_s = max(1800, walltime_hours * 3600 - 300)
    txt = "\n".join([
        "#!/bin/bash",
        f"#PBS -N {job_name}",
        "#PBS -l select=1:ncpus=1:mem=16gb",
        f"#PBS -l walltime={walltime_hours:02d}:00:00",
        "#PBS -q entry_imfdfkmq",
        "#PBS -j oe",
        "#PBS -r n",
        f"#PBS -o {run_dir}/{pbs_path.stem}.log",
        "#PBS -m abe",
        "#PBS -M pr21vyci@mailserver.tu-freiberg.de",
        "",
        "set -euo pipefail",
        f'RUN_DIR="{run_dir}"',
        'mkdir -p "${RUN_DIR}/attempts"',
        'cd "${RUN_DIR}"',
        'if [[ "$(pwd -P)" =~ ^/home/ ]]; then exit 88; fi',
        f'export JOB_NAME="{job_name}"',
        'export NOTIFICATION_CONFIG="${NOTIFICATION_CONFIG:-${HOME}/.config/adaptive-remeshing/notifications.env}"',
        'source "${RUN_DIR}/job_notifications.sh"',
        "notification_load_config",
        "notification_install_terminal_trap",
        "notify_start",
        "if ! type module >/dev/null 2>&1; then",
        "    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true",
        "fi",
        "module purge",
        "module load gcc/11.4.0 intel/2024.2.0 abaqus/2023",
        "module load python/gcc/11.4.0/3.11.7",
        "command -v ifort",
        f'ATTEMPT_ID="{job_name.lower()}_${{PBS_JOBID:-manual}}"',
        'ATTEMPT_DIR="${RUN_DIR}/attempts/${ATTEMPT_ID}"',
        'mkdir -p "${ATTEMPT_DIR}"',
        f'cp -p "${{RUN_DIR}}/{inp_name}" "${{ATTEMPT_DIR}}/{inp_name}"',
        f'cp -p "${{RUN_DIR}}/{uel_name}" "${{ATTEMPT_DIR}}/{uel_name}"',
        'cd "${ATTEMPT_DIR}"',
        (
            f'python3 "${{RUN_DIR}}/n2_execution_guard.py" run-watchdog '
            f'--work-dir "${{ATTEMPT_DIR}}" '
            f'--stdout-log "${{ATTEMPT_DIR}}/{job_name}_stdout.log" '
            f'--sta-path "${{ATTEMPT_DIR}}/{job_name}.sta" '
            f'--inactivity-s {inact_s} --wall-s {wall_s} '
            f'--exec-record "${{ATTEMPT_DIR}}/{job_name}_exec_record.json" '
            f'--attempt-id "${{ATTEMPT_ID}}" '
            f'--reservation-id "{reservation_id}" '
            f'-- abaqus job={job_name} input="{inp_name}" user="{uel_name}" cpus=1 memory="16 gb" {dc_flag}interactive'
        ),
        f'echo "{job_name}_FINISHED"',
        "",
    ])
    pbs_path.write_bytes(txt.encode("utf-8"))
    return sha256_file_lower(pbs_path)


def build_mode1_manifest(
    pkg_dir: Path,
    manifest_name: str,
    adapter: str,
    scientific_scope: str,
    technical_stage: str,
    batch_name: str,
    remote_run_dir: str,
    inp_path: Path,
    uel_path: Path,
    solve_job_id: str,
    solve_pbs_path: Path,
    datacheck_dat_name: str,
    solve_walltime_hours: int,
    purpose_solve: str,
    acceptance: str,
    extra_meta: Dict[str, Any],
) -> Path:
    pkg_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO_ROOT / NOTIF_SH_REL, pkg_dir / "job_notifications.sh")
    shutil.copy2(REPO_ROOT / GUARD_PY_REL, pkg_dir / "n2_execution_guard.py")
    shutil.copy2(uel_path, pkg_dir / uel_path.name)

    files = {
        inp_path.name: sha256_file_lower(inp_path),
        uel_path.name: sha256_file_lower(uel_path),
        "job_notifications.sh": sha256_file_lower(REPO_ROOT / NOTIF_SH_REL),
        "n2_execution_guard.py": sha256_file_lower(REPO_ROOT / GUARD_PY_REL),
        solve_pbs_path.name: sha256_file_lower(solve_pbs_path),
    }

    sv_cmd = f'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq {remote_run_dir}/{solve_pbs_path.name}"'
    sv_cmd_sha = sha256_str_lower(" ".join(sv_cmd.strip().split()))

    manifest: Dict[str, Any] = {
        "adapter": adapter,
        "batch_name": batch_name,
        "scientific_scope": scientific_scope,
        "technical_stage": technical_stage,
        "remote_run_dir": remote_run_dir,
        "max_submissions": 1,
        "automatic_retry": False,
        "purpose": purpose_solve,
        "acceptance": acceptance,
        "files": files,
        "jobs": [
            {
                "id": solve_job_id,
                "job_kind": "SOLVE",
                "execution_mode": "SOLVE",
                "datacheck": datacheck_dat_name,
                "input": inp_path.name,
                "user_subroutine": uel_path.name,
                "pbs": solve_pbs_path.name,
                "command": sv_cmd,
                "command_sha256": sv_cmd_sha,
                "cpus": 1,
                "memory_gb": 16,
                "walltime_hours": solve_walltime_hours,
                "queue": "entry_imfdfkmq",
                "execution": "single-rank serial",
                "mpi": False,
                "smp": False,
                "depends_on": [],
                "max_submissions": 1,
                "purpose": purpose_solve,
            },
        ],
    }
    manifest.update(extra_meta)
    man_path = pkg_dir / manifest_name
    man_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return man_path


def audit_extracted_donor_signal(donor_json: Path, donor_inp: Path | None) -> Dict[str, Any]:
    p = json.loads(donor_json.read_text(encoding="utf-8"))
    gp_d = [float(v) for v in p["gp_d"].values()]
    raw_sig = {
        "max_damage": max(gp_d),
        "fraction_ge_core": sum(1 for v in gp_d if v >= f1852.D_CORE) / len(gp_d),
        "d_core": f1852.D_CORE,
    }
    res: Dict[str, Any] = {
        "odb_path": p["odb_path"],
        "u_nodal_count": len(p["u_nodal"]),
        "n_phys_elements": p.get("n_phys_elements"),
        "raw_gp_d_max": raw_sig["max_damage"],
        "raw_gp_driver": f1852.select_driver(raw_sig, {"accepted": True, "step": "Step-2"}),
    }
    if donor_inp is not None:
        mesh = sba.load_physical_mesh(donor_inp)
        gp_map = {(int(k.split("_")[0]), int(k.split("_")[1])): float(v) for k, v in p["gp_d"].items()}
        dn = sba.gp_damage_to_nodal(mesh, gp_map)
        dn_vals = list(dn.values())
        nod_sig = {
            "max_damage": max(dn_vals),
            "fraction_ge_core": sum(1 for v in dn_vals if v >= f1852.D_CORE) / len(dn_vals),
            "d_core": f1852.D_CORE,
        }
        res["smoothed_nodal_d_max"] = nod_sig["max_damage"]
        res["smoothed_nodal_driver"] = f1852.select_driver(nod_sig, {"accepted": True, "step": "Step-2"})
    return res


def main() -> None:
    frozen_uel = REPO_ROOT / FROZEN_UEL_REL
    f1721_uel = REPO_ROOT / F1721_UEL_REL

    # 0. Audit existing extracted donor ODBs + F1852 raw-GP vs nodal signals
    donor_audit = {
        "case1_f1769": audit_extracted_donor_signal(HERE / "c1_f1769_donor_extracted.json", REPO_ROOT / "models/pandey_kumar_mode1/291_method_c_case1/PK_METHOD_C_CASE1_COARSE_PHYS.inp"),
        "case2_f1735": audit_extracted_donor_signal(HERE / "c2_f1735_donor_extracted.json", None),
        "case4_f1720": audit_extracted_donor_signal(HERE / "case4_f1720_coarse_donor_frame178.json", REPO_ROOT / "models/pandey_kumar_mode1/213_f1720_coarse_coupled/PK_F1720_COARSE_COUPLED.inp"),
    }
    assert donor_audit["case4_f1720"]["raw_gp_driver"] == "CONSTRUCTED_DAMAGE_ENVELOPE"
    assert donor_audit["case4_f1720"]["smoothed_nodal_driver"] == "NATIVE_ABAQUS_STRESS_RECOVERY_ERROR"

    # --- 1. Case 1 Fresh C00 Donor-Generation Package ---
    c1_dir = REPO_ROOT / "models/pandey_kumar_mode1/335_case1_c00_donor_exec"
    c1_inp = c1_dir / "PK_C1_C00_DONOR_T1.inp"
    c1_stats = emit_c00_donor_deck_from_coarse(
        REPO_ROOT / "models/pandey_kumar_mode1/291_method_c_case1/PK_METHOD_C_CASE1_COARSE_JOB1.inp",
        c1_inp,
        "Case 1",
    )
    write_watchdog_pbs(
        c1_dir / "submit_PK_C1_C00_DONOR_T1.pbs", "PK_C1_C00_DONOR_T1",
        "/scratchtemp/pr21vyci/runs/mode1_case1_c00_donor", c1_inp.name, frozen_uel.name,
        2, "RES-M1C1-C00-DONOR-T1-SOLVE", datacheck=False,
    )
    c1_man = build_mode1_manifest(
        c1_dir, "M1_C1_C00_DONOR_T1_MANIFEST.json",
        adapter="mode1-qualified-batch-v2", scientific_scope="MODE1", technical_stage="C1-2",
        batch_name="M1_C1_C00_DONOR_T1",
        remote_run_dir="/scratchtemp/pr21vyci/runs/mode1_case1_c00_donor",
        inp_path=c1_inp, uel_path=frozen_uel,
        solve_job_id="PK_C1_C00_DONOR_T1", solve_pbs_path=c1_dir / "submit_PK_C1_C00_DONOR_T1.pbs",
        datacheck_dat_name="PK_C1_C00_DONOR_T1_DC.dat",
        solve_walltime_hours=2,
        purpose_solve="Case 1 fresh C00 donor-generation solve (u2=0.0->0.0100 mm, full *NODE OUTPUT U + SDV/MISESERI) to supply authentic full-field donor state after verifying historical ODBs lacked full nodal U",
        acceptance="Exit 0, clean datacheck/solve, full-field U (2,988 nodes) + SDV1/SDV2/MISESERI in ODB through crack initiation (d_max>=0.50), N_RP U2/RF2 curve recorded; labeled LEVEL1_DIAGNOSTIC_ONLY",
        extra_meta={
            "diagnostic_classification": "LEVEL1_DIAGNOSTIC_ONLY__NOT_STRICT_QUALIFICATION",
            "historical_storage_audit": "UNAVAILABLE_FULL_U (PK_F1769_C1_DONOR.odb has N_RP node 999999 only in U)",
            "mesh_stats": c1_stats,
        },
    )

    # --- 2. Case 2 Fresh C00 Donor-Generation Package ---
    c2_dir = REPO_ROOT / "models/pandey_kumar_mode1/336_case2_c00_donor_exec"
    c2_inp = c2_dir / "PK_C2_C00_DONOR_T1.inp"
    c2_stats = emit_c00_donor_deck_from_coarse(
        REPO_ROOT / "models/pandey_kumar_mode1/292_method_c_case2/PK_METHOD_C_CASE2_COARSE_JOB1.inp",
        c2_inp,
        "Case 2",
    )
    write_watchdog_pbs(
        c2_dir / "submit_PK_C2_C00_DONOR_T1.pbs", "PK_C2_C00_DONOR_T1",
        "/scratchtemp/pr21vyci/runs/mode1_case2_c00_donor", c2_inp.name, frozen_uel.name,
        2, "RES-M1C2-C00-DONOR-T1-SOLVE", datacheck=False,
    )
    c2_man = build_mode1_manifest(
        c2_dir, "M1_C2_C00_DONOR_T1_MANIFEST.json",
        adapter="mode1-qualified-batch-v2", scientific_scope="MODE1", technical_stage="C1-2",
        batch_name="M1_C2_C00_DONOR_T1",
        remote_run_dir="/scratchtemp/pr21vyci/runs/mode1_case2_c00_donor",
        inp_path=c2_inp, uel_path=frozen_uel,
        solve_job_id="PK_C2_C00_DONOR_T1", solve_pbs_path=c2_dir / "submit_PK_C2_C00_DONOR_T1.pbs",
        datacheck_dat_name="PK_C2_C00_DONOR_T1_DC.dat",
        solve_walltime_hours=2,
        purpose_solve="Case 2 fresh C00 donor-generation solve (u2=0.0->0.0100 mm, full *NODE OUTPUT U + SDV/MISESERI) to supply authentic full-field donor state & audit GP temporal monotonicity",
        acceptance="Exit 0, clean datacheck/solve, full-field U (3,010 nodes) + SDV1/SDV2/MISESERI in ODB through crack initiation (d_max>=0.50), N_RP U2/RF2 curve + min temporal delta_d recorded; labeled LEVEL1_DIAGNOSTIC_ONLY",
        extra_meta={
            "diagnostic_classification": "LEVEL1_DIAGNOSTIC_ONLY__NOT_STRICT_QUALIFICATION",
            "historical_storage_audit": "UNAVAILABLE_FULL_U (PK_F1735_CASE_2_FRAC.odb has N_RP node 999999 only in U)",
            "mesh_stats": c2_stats,
        },
    )

    # --- 3. Case 4 Extended Committed-Coupling Pilot (F1721 2ECEB8B3) + F1852 Signal Audit ---
    c4_dir = REPO_ROOT / "models/pandey_kumar_mode1/334_crossbench_committed_obstacle_v1"
    c4_inp = c4_dir / "PK_C4_COMMITTED_EXT_T1.inp"
    pilot_txt = (REPO_ROOT / "models/pandey_kumar_mode1/214_f1720_adapted_mesh/PK_F1721_CAUSAL_PILOT.inp").read_text(encoding="utf-8")
    ext_txt = pilot_txt.replace(
        "** STEP 2: Critical Fracture Propagation to uy = 0.00580 mm (Bounded Causal Pilot)\n"
        "** Retains F1720 *STATIC automatic incrementation (dt_initial=0.0025, dt_min=1.0e-9)\n"
        "** Sets Step 2 time period T2 = 0.2666666666667 to preserve physical loading rate 0.0030 mm/time",
        "** STEP 2: Extended Committed-Coupling Propagation to uy = 0.00850 mm (Case 4 Verification)\n"
        "** Retains F1720 *STATIC automatic incrementation (dt_initial=0.0025, dt_min=1.0e-9)\n"
        "** Sets Step 2 time period T2 = 1.1666666666667 to preserve physical loading rate 0.0030 mm/time",
    ).replace(
        "0.0025, 0.2666666666667, 1.0e-9, 0.0025",
        "0.0025, 1.1666666666667, 1.0e-9, 0.0025",
    ).replace(
        "N_RP, 2, 2, 0.00580",
        "N_RP, 2, 2, 0.00850",
    )
    assert "0.00850" in ext_txt and "1.1666666666667" in ext_txt
    c4_inp.write_bytes(ext_txt.encode("utf-8"))

    write_watchdog_pbs(
        c4_dir / "submit_PK_C4_COMMITTED_EXT_T1.pbs", "PK_C4_COMMITTED_EXT_T1",
        "/scratchtemp/pr21vyci/runs/mode1_case4_f1721_ext", c4_inp.name, f1721_uel.name,
        4, "RES-M1C4-F1721-EXT-T1-SOLVE", datacheck=False,
    )
    c4_man = build_mode1_manifest(
        c4_dir, "M1_C4_COMMITTED_EXT_T1_MANIFEST.json",
        adapter="mode1-five-hole-staggered-v1",
        scientific_scope="FIVE_HOLE",
        technical_stage="FIVE_HOLE_CAUSAL_PILOT",
        batch_name="M1_C4_COMMITTED_EXT_T1",
        remote_run_dir="/scratchtemp/pr21vyci/runs/mode1_case4_f1721_ext",
        inp_path=c4_inp, uel_path=f1721_uel,
        solve_job_id="PK_C4_COMMITTED_EXT_T1", solve_pbs_path=c4_dir / "submit_PK_C4_COMMITTED_EXT_T1.pbs",
        datacheck_dat_name="PK_C4_COMMITTED_EXT_T1_DC.dat",
        solve_walltime_hours=4,
        purpose_solve="Case 4 F1721 (2ECEB8B3) extended causal committed-state coupling solve (uy=0.0050 -> 0.00850 mm) past historical 0.00580 truncation & 0.006451 barrier toward h3-h4 ligament failure",
        acceptance="Exit 0, advance past uy=0.00580 mm and uy=0.006451 mm without cutback barrier, record max d, h3-h4 ligament topology, RF2 peak/drop, and GP temporal irreversibility",
        extra_meta={
            "def04_isolated_shared_uel_candidate": "models/pandey_kumar_mode1/334_crossbench_committed_obstacle_v1/f42_mixed_uel_committed_obstacle_exp_v2.for",
            "f1852_unsmoothed_gp_signal_audit": donor_audit["case4_f1720"],
        },
    )

    audit = {
        "historical_donor_audit": donor_audit,
        "case1_manifest": str(c1_man.relative_to(REPO_ROOT)).replace("\\", "/"),
        "case1_manifest_sha256": sha256_file_lower(c1_man),
        "case1_mesh": c1_stats,
        "case2_manifest": str(c2_man.relative_to(REPO_ROOT)).replace("\\", "/"),
        "case2_manifest_sha256": sha256_file_lower(c2_man),
        "case2_mesh": c2_stats,
        "case4_manifest": str(c4_man.relative_to(REPO_ROOT)).replace("\\", "/"),
        "case4_manifest_sha256": sha256_file_lower(c4_man),
    }
    (HERE / "CROSS_BENCHMARK_NATIVE_PACKAGE_AUDIT_20261216.json").write_text(
        json.dumps(audit, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    main()
