#!/usr/bin/env python3
"""Build non-executable P0 Case 1 C00 admissible donor package under EXP_V5_R1 (40D3803C).

Preserves historical P0_case1_c00_exp5_donor (EXP_V5 457CBAA0) and canonical Case 1
source (models/pandey_kumar_mode1/291_method_c_case1/PK_METHOD_C_CASE1_COARSE_JOB1.inp)
completely untouched.

Creates versioned P0_case1_c00_exp5_r1_donor/{dc,solve} binding:
  - Unchanged EXP_V5_R1 (40D3803C..., anchor 4668DEFB...)
  - Canonical Case 1 straight edge-notched 1x1 mm plate (0.5 mm slit at y=0.5 mm, no hole;
    2,988 nodes, 2,818 quads + 88 tris = 2,906 physical elements; E=210 GPa, nu=0.30,
    Gc=0.0027 kN/mm, l0=0.0075 mm, k=1e-7)
  - Valid active output & BC contract:
      * Zero UR3 requests; zero N_RP DOF-1 BC (active RP DOF is 2 only)
      * *NSET, NSET=N_PHYS, GENERATE (1..2988)
      * *NODE PRINT, FREQ=5, NSET=N_PHYS / U1, U2, U3 (authoritative nodal phase field)
      * *NODE PRINT, FREQ=1, NSET=N_RP / U2, RF2 (every accepted increment)
      * *OUTPUT, FIELD, FREQUENCY=1 on N_PHYS (U), N_RP (U, RF), N_BOTTOM (RF), umatelem (MISESERI, MISESAVG, S, EVOL, SDV)
      * 100% accepted-increment double-precision .msg commit audit (all 2,988 nodes) + uel_energy_balance.csv + Step-1 cb_committed_state_v3.bin
  - Strict two-stage DC -> SOLVE structure (1 CPU, 16 GB, 1h DC / 2h SOLVE, single-rank serial,
    max_submissions=1, automatic_retry=false, dual-channel notifications, n2_execution_guard.py
    verify-datacheck receipt). NON-EXECUTABLE pending independent review.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys

REPO_ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
A6_MAT = (
    REPO_ROOT
    / "models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_IRR_EXP_OBSTACLE_V1/run_irr_exp_obstacle_v1_matrix.py"
)

sys.path.insert(0, str(HERE))
import shared_deck_and_pkg_builder_v2 as bld  # noqa: E402

EXP_V5_R1_REL = "models/pandey_kumar_mode1/334_crossbench_committed_obstacle_v1/f42_mixed_uel_committed_obstacle_exp_v5_r1.for"
EXP_V5_R1_SHA256 = "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120"
EXP_V5_R1_ANCHOR = "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F"

OLD_P0_INP = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_donor/PK_C1_C00_EXP5_DONOR.inp"
OLD_P0_OB = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_donor/cb_obstacle_v1.txt"
CANON_C1_INP = REPO_ROOT / "models/pandey_kumar_mode1/291_method_c_case1/PK_METHOD_C_CASE1_COARSE_JOB1.inp"
OUT_ROOT = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor"


def _sha256_lower(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().lower()


def _sha256_file_lower(path: Path) -> str:
    return _sha256_lower(path.read_bytes())


def _load_a6():
    spec = importlib.util.spec_from_file_location("a6_mat_p0r1", str(A6_MAT))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_p0_r1_deck(out_inp: Path) -> str:
    txt = OLD_P0_INP.read_text(encoding="utf-8")
    assert _sha256_file_lower(OLD_P0_INP) == "d04849e31db2d1b5468b5223d8c85609765df454908bbe1a2ed8cc32be5ddfd5"
    replacements = [
        (
            "** Abaqus Input Deck - EXP_V5 (457CBAA0) Shared Method C",
            f"** Abaqus Input Deck - EXP_V5_R1 ({EXP_V5_R1_SHA256[:8]}) Shared Method C",
        ),
        (
            "** Job Label: PK_C1_C00_EXP5_DONOR",
            "** Job Label: PK_C1_C00_EXP5R1_DONOR",
        ),
        (
            "EXP_V5 Method C PK_C1_C00_EXP5_DONOR",
            "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR",
        ),
        (
            "*NSET, NSET=N_RP\n999999",
            "*NSET, NSET=N_PHYS, GENERATE\n1, 2988, 1\n*NSET, NSET=N_RP\n999999",
        ),
        (
            "N_TOP, 1, 1, 0.0\nN_RP, 1, 1, 0.0\nN_RP, 2, 2, 0.005000",
            "N_TOP, 1, 1, 0.0\nN_RP, 2, 2, 0.005000",
        ),
        (
            "*OUTPUT, FIELD, FREQUENCY=5\n*NODE OUTPUT\nU\n*NODE OUTPUT, NSET=N_RP\nU, RF\n*NODE OUTPUT, NSET=N_BOTTOM\nRF\n*ELEMENT OUTPUT, ELSET=umatelem\nMISESERI, MISESAVG, S, EVOL, SDV\n*NODE PRINT, FREQ=1, NSET=N_RP\nU2, RF2",
            "*OUTPUT, FIELD, FREQUENCY=1\n*NODE OUTPUT, NSET=N_PHYS\nU\n*NODE OUTPUT, NSET=N_RP\nU, RF\n*NODE OUTPUT, NSET=N_BOTTOM\nRF\n*ELEMENT OUTPUT, ELSET=umatelem\nMISESERI, MISESAVG, S, EVOL, SDV\n*NODE PRINT, FREQ=1, NSET=N_RP\nU2, RF2\n*NODE PRINT, FREQ=5, NSET=N_PHYS\nU1, U2, U3",
        ),
    ]
    for old, new in replacements:
        assert old in txt, f"Pattern not found: {old!r}"
        txt = txt.replace(old, new)
    assert "UR3" not in txt and "U, UR" not in txt
    assert "N_RP, 1, 1" not in txt
    assert txt.count("*NODE PRINT, FREQ=5, NSET=N_PHYS") == 2
    assert txt.count("*OUTPUT, FIELD, FREQUENCY=1") == 2
    out_inp.parent.mkdir(parents=True, exist_ok=True)
    out_inp.write_bytes(txt.encode("utf-8"))
    return _sha256_file_lower(out_inp)


def parse_p0_mesh_and_bounds():
    lines = OLD_P0_OB.read_text(encoding="ascii").splitlines()
    i_lb0, i_lb1 = lines.index("BEGIND_LB"), lines.index("ENDOFD_LB")
    i_c0, i_c1 = lines.index("BEGINCONN"), lines.index("ENDOFCONN")
    bounds = []
    for ln in lines[i_lb0 + 1 : i_lb1]:
        nid, lb, ub = ln.split()
        bounds.append((int(nid), float(lb), float(ub)))
    elems = []
    for ln in lines[i_c0 + 1 : i_c1]:
        parts = [int(x) for x in ln.split()]
        elems.append((parts[0], parts[1], parts[2], parts[3:]))
    assert len(bounds) == 2988 and len(elems) == 2906
    return bounds, elems


def write_p0_contracts(
    pkg_dir: Path,
    *,
    job_name: str,
    inp_sha256_upper: str,
    campaign_id: str,
    operation_id: str,
    attempt_id: str,
    auth_id: str,
    bounds,
    elems,
):
    mod = _load_a6()
    nn = len(bounds)
    nphys = len(elems)
    ih2, ih3 = mod.obst_digests(nn, bounds, elems)
    conn_bytes = "\n".join(
        f"{eid} {jt} {nl} " + " ".join(str(c) for c in conn) for eid, jt, nl, conn in elems
    ).encode("ascii")
    mesh_sha = hashlib.sha256(conn_bytes).hexdigest().upper()
    assert mesh_sha == "9F983914FB4026A3FE62D04E1F46D2846353E7DE38433CF6FFCFFF4247D0A8F0"
    assert mod.hex16(ih2) == "EFBF2E29EC1089B9"
    assert mod.hex16(ih3) == "BC3A71AE5B72C41A"

    ob_lines = [
        "A6OBSTACLE v1",
        f"uel_anchor={EXP_V5_R1_ANCHOR}",
        f"nphys={nphys}",
        f"nnode={nn}",
        f"mesh_sha256={mesh_sha}",
        f"d_lb_digest={mod.hex16(ih2)}",
        f"conn_digest={mod.hex16(ih3)}",
        "BEGIND_LB",
    ]
    ob_lines.extend(f"{nid} {vlb:.17g} {vub:.17g}" for nid, vlb, vub in bounds)
    ob_lines.append("ENDOFD_LB")
    ob_lines.append("BEGINCONN")
    ob_lines.extend(
        f"{eid} {jt} {nl} " + " ".join(str(c) for c in conn) for eid, jt, nl, conn in elems
    )
    ob_lines.extend(["ENDOFCONN", "ENDOFOBSTACLE"])
    ob_bytes = ("\n".join(ob_lines) + "\n").encode("ascii")

    c = {
        "magic": "A6EXECMODE v3",
        "mode": "FRESH",
        "job": job_name,
        "pred": "NONE",
        "nphys": nphys,
        "pred_dir": "NONE",
        "campaign": campaign_id,
        "operation": operation_id,
        "uel_sha256": EXP_V5_R1_SHA256,
        "uel_anchor_sha256": EXP_V5_R1_ANCHOR,
        "deck_sha256": inp_sha256_upper.upper(),
        "mesh_sha256": mesh_sha,
        "pred_reservation": "NONE",
        "hold_step": 0,
        "hold_inc": 0,
        "snapshot_sha256": "NONE",
        "receipt_sha256": "NONE",
        "schema": mod.SCHEMA,
        "marker_bytes": mod.MRKB,
        "attempt": attempt_id,
        "auth_id": auth_id,
        "auth_sha256": None,
        "auth_digest_file": mod.AUTH_SHA,
    }
    auth_bytes = ("\n".join(mod._auth_lines(c)) + "\n").encode("ascii")
    auth_sha = mod.sha256_bytes(auth_bytes)
    c["auth_sha256"] = auth_sha
    desc_lines = [
        (f"auth_sha256={auth_sha}") if ln.startswith("auth_sha256=") else ln
        for ln in mod._desc_lines(c)
    ]
    desc_bytes = ("\n".join(desc_lines) + "\n").encode("ascii")
    desc_sha = mod.sha256_bytes(desc_bytes)
    ob_sha = mod.sha256_bytes(ob_bytes)

    written = {}
    for fname, raw in [
        (mod.DESC, desc_bytes),
        (mod.DESC_SHA, (desc_sha + "\n").encode("ascii")),
        (mod.AUTH, auth_bytes),
        (mod.AUTH_SHA, (auth_sha + "\n").encode("ascii")),
        (mod.OBST, ob_bytes),
        (mod.OBST_SHA, (ob_sha + "\n").encode("ascii")),
    ]:
        (pkg_dir / fname).write_bytes(raw)
        written[fname] = _sha256_lower(raw)

    return {
        "nnode": nn,
        "nphys": nphys,
        "mesh_sha256": mesh_sha,
        "d_lb_digest": mod.hex16(ih2),
        "conn_digest": mod.hex16(ih3),
        "d_lb_max": max(v for _, v, _ in bounds),
        "d_lb_min": min(v for _, v, _ in bounds),
        "contract_files": written,
    }


def write_p0_pbs(
    pbs_path: Path,
    *,
    job_base: str,
    run_dir: str,
    inp_name: str,
    uel_name: str,
    walltime_hours: int,
    reservation_id: str,
    datacheck: bool,
    expected_inp_sha256: str = "",
    expected_uel_sha256: str = "",
) -> str:
    job_id = f"{job_base}_DC" if datacheck else job_base
    inact = 1800 if datacheck else 7200
    wall_s = walltime_hours * 3600 - 300
    dc_flag = " datacheck" if datacheck else ""
    lines = [
        "#!/bin/bash",
        f"#PBS -N {job_id}",
        "#PBS -l select=1:ncpus=1:mem=16gb",
        f"#PBS -l walltime={walltime_hours:02d}:00:00",
        "#PBS -q entry_imfdfkmq",
        "#PBS -j oe",
        "#PBS -r n",
        f"#PBS -o {run_dir}/submit_{job_id}.log",
        "#PBS -m abe",
        "#PBS -M pr21vyci@mailserver.tu-freiberg.de",
        "",
        "set -euo pipefail",
        f'RUN_DIR="{run_dir}"',
        'mkdir -p "${RUN_DIR}/attempts"',
        'cd "${RUN_DIR}"',
        'if [[ "$(pwd -P)" =~ ^/home/ ]]; then exit 88; fi',
        f'export JOB_NAME="{job_id}"',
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
        f'ATTEMPT_ID="{job_id.lower()}_${{PBS_JOBID:-manual}}"',
        'ATTEMPT_DIR="${RUN_DIR}/attempts/${ATTEMPT_ID}"',
        'mkdir -p "${ATTEMPT_DIR}"',
        f'cp -p "${{RUN_DIR}}/{inp_name}" "${{ATTEMPT_DIR}}/{inp_name}"',
        f'cp -p "${{RUN_DIR}}/{uel_name}" "${{ATTEMPT_DIR}}/{uel_name}"',
        "for CF in cb_exec_mode_v3.txt cb_exec_mode_v3.sha256 cb_attempt_auth_v1.txt cb_attempt_auth_v1.sha256 cb_obstacle_v1.txt cb_obstacle_v1.sha256; do",
        '    cp -p "${RUN_DIR}/${CF}" "${ATTEMPT_DIR}/${CF}"',
        "done",
        'cd "${ATTEMPT_DIR}"',
    ]
    if datacheck:
        lines.extend([
            "set +e",
            f'python3 "${{RUN_DIR}}/n2_execution_guard.py" run-watchdog --work-dir "${{ATTEMPT_DIR}}" --stdout-log "${{ATTEMPT_DIR}}/{job_id}_stdout.log" --sta-path "${{ATTEMPT_DIR}}/{job_id}.sta" --inactivity-s {inact} --wall-s {wall_s} --exec-record "${{ATTEMPT_DIR}}/{job_id}_exec_record.json" --attempt-id "${{ATTEMPT_ID}}" --reservation-id "{reservation_id}" -- abaqus job={job_id} input="{inp_name}" user="{uel_name}" cpus=1 memory="16 gb"{dc_flag} interactive',
            "DC_RC=$?",
            "set -e",
            f'if [[ -f "${{ATTEMPT_DIR}}/{job_id}.dat" ]]; then cp -p "${{ATTEMPT_DIR}}/{job_id}.dat" "${{RUN_DIR}}/{job_id}.dat"; fi',
            f'python3 "${{RUN_DIR}}/n2_execution_guard.py" verify-datacheck --binding "${{RUN_DIR}}/M1_G0_DC_BINDING.json" --work-dir "${{ATTEMPT_DIR}}" --dc-job "{job_id}" --solve-job "{job_base}" --inp "{inp_name}" --expected-inp-sha256 "{expected_inp_sha256}" --uel "{uel_name}" --expected-uel-sha256 "{expected_uel_sha256}" --dc-rc "${{DC_RC}}" --exec-record "${{ATTEMPT_DIR}}/{job_id}_exec_record.json" --out-json "${{ATTEMPT_DIR}}/G0_EXP5_DATACHECK_RECEIPT.json"',
            "VERIFY_RC=$?",
            'if [[ "${DC_RC}" -ne 0 ]]; then exit "${DC_RC}"; fi',
            'if [[ "${VERIFY_RC}" -ne 0 ]]; then exit "${VERIFY_RC}"; fi',
        ])
    else:
        lines.append(
            f'python3 "${{RUN_DIR}}/n2_execution_guard.py" run-watchdog --work-dir "${{ATTEMPT_DIR}}" --stdout-log "${{ATTEMPT_DIR}}/{job_id}_stdout.log" --sta-path "${{ATTEMPT_DIR}}/{job_id}.sta" --inactivity-s {inact} --wall-s {wall_s} --exec-record "${{ATTEMPT_DIR}}/{job_id}_exec_record.json" --attempt-id "${{ATTEMPT_ID}}" --reservation-id "{reservation_id}" -- abaqus job={job_id} input="{inp_name}" user="{uel_name}" cpus=1 memory="16 gb" interactive'
        )
    lines.append(f'echo "{job_id}_FINISHED"')
    raw = ("\n".join(lines) + "\n").encode("utf-8")
    pbs_path.write_bytes(raw)
    return _sha256_lower(raw)


def main() -> int:
    uel_src = REPO_ROOT / EXP_V5_R1_REL
    assert _sha256_file_lower(uel_src).upper() == EXP_V5_R1_SHA256
    bounds, elems = parse_p0_mesh_and_bounds()

    dc_dir = OUT_ROOT / "dc"
    sv_dir = OUT_ROOT / "solve"
    dc_dir.mkdir(parents=True, exist_ok=True)
    sv_dir.mkdir(parents=True, exist_ok=True)

    inp_name = "PK_C1_C00_EXP5R1_DONOR.inp"
    inp_sha = build_p0_r1_deck(dc_dir / inp_name)
    shutil.copy2(dc_dir / inp_name, sv_dir / inp_name)
    assert _sha256_file_lower(sv_dir / inp_name) == inp_sha

    for d in (dc_dir, sv_dir):
        shutil.copy2(uel_src, d / uel_src.name)
        shutil.copy2(REPO_ROOT / bld.NOTIF_SH_REL, d / "job_notifications.sh")
        shutil.copy2(REPO_ROOT / bld.GUARD_PY_REL, d / "n2_execution_guard.py")

    dc_run_dir = "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_dc"
    sv_run_dir = "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_solve"

    dc_contract = write_p0_contracts(
        dc_dir,
        job_name="PK_C1_C00_EXP5R1_DONOR_DC",
        inp_sha256_upper=inp_sha.upper(),
        campaign_id="CROSSBENCH_EXP_V5_R1_P0_CASE1",
        operation_id="P0_C1_C00_EXP5R1_DONOR_DC",
        attempt_id="P0-C1-C00-EXP5R1-DC-0001",
        auth_id="P0-C1-C00-EXP5R1-DC-AUTH-0001",
        bounds=bounds,
        elems=elems,
    )
    sv_contract = write_p0_contracts(
        sv_dir,
        job_name="PK_C1_C00_EXP5R1_DONOR",
        inp_sha256_upper=inp_sha.upper(),
        campaign_id="CROSSBENCH_EXP_V5_R1_P0_CASE1",
        operation_id="P0_C1_C00_EXP5R1_DONOR_SOLVE",
        attempt_id="P0-C1-C00-EXP5R1-SOLVE-0001",
        auth_id="P0-C1-C00-EXP5R1-SOLVE-AUTH-0001",
        bounds=bounds,
        elems=elems,
    )

    dc_pbs = dc_dir / "submit_PK_C1_C00_EXP5R1_DONOR_DC.pbs"
    sv_pbs = sv_dir / "submit_PK_C1_C00_EXP5R1_DONOR.pbs"
    dc_pbs_sha = write_p0_pbs(
        dc_pbs,
        job_base="PK_C1_C00_EXP5R1_DONOR",
        run_dir=dc_run_dir,
        inp_name=inp_name,
        uel_name=uel_src.name,
        walltime_hours=1,
        reservation_id="RES-M1P0-C1-C00-EXP5R1-DC-0001",
        datacheck=True,
        expected_inp_sha256=inp_sha.upper(),
        expected_uel_sha256=EXP_V5_R1_SHA256,
    )
    sv_pbs_sha = write_p0_pbs(
        sv_pbs,
        job_base="PK_C1_C00_EXP5R1_DONOR",
        run_dir=sv_run_dir,
        inp_name=inp_name,
        uel_name=uel_src.name,
        walltime_hours=2,
        reservation_id="RES-M1P0-C1-C00-EXP5R1-SOLVE-0001",
        datacheck=False,
    )

    def _build_manifest(stage: int):
        is_dc = stage == 1
        d = dc_dir if is_dc else sv_dir
        job_id = "PK_C1_C00_EXP5R1_DONOR_DC" if is_dc else "PK_C1_C00_EXP5R1_DONOR"
        run_dir = dc_run_dir if is_dc else sv_run_dir
        pbs_p = dc_pbs if is_dc else sv_pbs
        pbs_sha = dc_pbs_sha if is_dc else sv_pbs_sha
        csum = dc_contract if is_dc else sv_contract
        wall_h = 1 if is_dc else 2
        cmd = (
            f'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 '
            f'-RemoteCommand "qsub -q entry_imfdfkmq {run_dir}/{pbs_p.name}"'
        )
        cmd_sha = _sha256_lower(" ".join(cmd.strip().split()).encode("utf-8"))
        files = {
            inp_name: inp_sha,
            uel_src.name: EXP_V5_R1_SHA256.lower(),
            "job_notifications.sh": _sha256_file_lower(d / "job_notifications.sh"),
            "n2_execution_guard.py": _sha256_file_lower(d / "n2_execution_guard.py"),
            pbs_p.name: pbs_sha,
        }
        files.update(csum["contract_files"])
        man = {
            "adapter": "mode1-exp-v5-g0-patch-v1",
            "batch_name": "M1_P0_C1_C00_EXP5R1_DONOR_DC" if is_dc else "M1_P0_C1_C00_EXP5R1_DONOR",
            "scientific_scope": "MODE1",
            "technical_stage": "P0_CASE1_C00_EXP5R1_ADMISSIBLE_DONOR",
            "campaign_id": "CROSSBENCH_EXP_V5_R1_P0_CASE1",
            "operation_id": "P0_C1_C00_EXP5R1_DONOR_DC" if is_dc else "P0_C1_C00_EXP5R1_DONOR_SOLVE",
            "g0_qualification_contract": (
                "EXP_V5_R1_P0_C1_C00_DC_EXACT_BINDING_V1" if is_dc else "EXP_V5_R1_P0_C1_C00_SOLVE_EXACT_BINDING_V1"
            ),
            "execution_authorization_status": "NON_EXECUTABLE_DRAFT_PENDING_INDEPENDENT_REVIEW",
            "stage": stage,
            "stage_kind": "HOLD_DATACHECK" if is_dc else "DONOR_SOLVE",
            "stage_job_name": job_id,
            "remote_run_dir": run_dir,
            "max_submissions": 1,
            "automatic_retry": False,
            "geometry_and_physics_provenance": {
                "canonical_source_deck": "models/pandey_kumar_mode1/291_method_c_case1/PK_METHOD_C_CASE1_COARSE_JOB1.inp",
                "canonical_source_sha256": _sha256_file_lower(CANON_C1_INP).upper(),
                "specimen": "Canonical Case 1 straight edge-notched 1.0 x 1.0 mm plate, 0.5 mm open slit at y = 0.5 mm, NO hole",
                "mesh": "2,988 nodes, 2,818 Q4 + 88 T3 = 2,906 physical elements (0 hanging equations)",
                "material": "E = 210.0 GPa, nu = 0.30, Gc = 0.0027 kN/mm, l0 = 0.0075 mm, k = 1e-7",
                "loading": "Step-1: u2 = 0 -> 0.0050 mm (dt=0.05); Step-2: u2 = 0.0050 -> 0.0100 mm (dt=0.002)",
                "output_instrumentation": [
                    "*NODE PRINT, FREQ=5, NSET=N_PHYS / U1, U2, U3 (authoritative nodal phase field)",
                    "*NODE PRINT, FREQ=1, NSET=N_RP / U2, RF2 (every accepted increment)",
                    "*OUTPUT, FIELD, FREQUENCY=1 on N_PHYS (U), N_RP (U, RF), N_BOTTOM (RF), umatelem (MISESERI, MISESAVG, S, EVOL, SDV)",
                    "100% accepted-increment double-precision .msg commit audit (A6-EXP_V1: accepted increment committed, all 2,988 nodes)",
                    "uel_energy_balance.csv (100% accepted increments) + Step-1 cb_committed_state_v3.bin / cb_hold_receipt_v3.manifest",
                    "Zero UR3 output requests; zero inactive N_RP DOF-1 BC",
                ],
            },
            "purpose": (
                f"P0 Case 1 C00 Admissible Donor [{'DC' if is_dc else 'SOLVE'}]: canonical 2,906-el straight edge-notched plate under unchanged EXP_V5_R1 ({EXP_V5_R1_SHA256[:8]})"
            ),
            "acceptance_criteria": (
                [
                    "AC-P0C1-DC-1: Stage-1 datacheck Exit 0 & ANALYSIS DATACHECK COMPLETE with EXP_V5_R1 40D3803C and A6-EXP_V1 obstacle authenticated (nnode=2988, nelem=2906)",
                    "AC-P0C1-DC-2: Zero ***ERROR, zero UR3 warnings, zero inactive N_RP DOF-1 warnings",
                    "AC-P0C1-DC-3: Distinct PKG312_R2_N2_DATACHECK_RECEIPT_V1 (G0_EXP5_DATACHECK_RECEIPT.json inside isolated mode1_c1_c00_exp5r1_donor_dc attempt) passed=true",
                ]
                if is_dc
                else [
                    "AC-P0C1-SOLVE-1: Stage-2 SOLVE Exit 0 after authenticated Stage-1 DC receipt; RL_ARMED=0, zero forrtl errors",
                    "AC-P0C1-SOLVE-2: 100% accepted-increment irreversibility via .msg double-precision commit audit (all 2,988 nodes, d_lb_viol<=1e-7, d_ub_viol<=1e-7) + FREQ=1 ODB SDV1/SDV2 (0 decreases) + FREQ=5 DAT nodal U3 & reconstructed bilinear GP d (0 healing violations beyond 1e-7)",
                    "AC-P0C1-SOLVE-3: Strict bounds -1e-7 <= d <= 1+1e-7 across all sampled nodal U3, bilinear GP d, and overlay SDV1",
                    "AC-P0C1-SOLVE-4: Explicit separation of element-mean SDV1 vs bilinear GP d reconstructed from DAT nodal U3; authentic Step-1 cb_committed_state_v3.bin verified by IMIX8 digest & SDV2 parity",
                    "AC-P0C1-SOLVE-5: Clean candidate C00 donor checkpoint selected causally (aligned with FREQ=5 DAT U3 + FREQ=10 *RESTART, max damage >= 0.5, pre-complete-fracture) for subsequent FIX-13 C01 single-level transfer",
                ]
            ),
            "acceptance": (
                "Stage-1 DC Exit 0, A6-EXP_V1 authenticated (2988 nodes / 2906 elems), zero UR3/N_RP warnings, G0_EXP5_DATACHECK_RECEIPT passed=true"
                if is_dc
                else "Stage-2 SOLVE Exit 0, 100% accepted-increment .msg + ODB FREQ=1 + DAT FREQ=5 irreversibility <=1e-7, bounds [0,1]+-1e-7, authentic Step-1 snapshot & causal C00 donor checkpoint for C01 FIX-13"
            ),
            "uel_source": EXP_V5_R1_REL,
            "uel_sha256": EXP_V5_R1_SHA256,
            "uel_content_anchor_sha256": EXP_V5_R1_ANCHOR,
            "launched_deck_sha256": inp_sha.upper(),
            "canonical_mesh_sha256": csum["mesh_sha256"],
            "nphys": 2906,
            "nnode": 2988,
            "schema": "A6CBSTATE_v3",
            "marker_bytes": 4,
            "attempt_id": "P0-C1-C00-EXP5R1-DC-0001" if is_dc else "P0-C1-C00-EXP5R1-SOLVE-0001",
            "auth_id": "P0-C1-C00-EXP5R1-DC-AUTH-0001" if is_dc else "P0-C1-C00-EXP5R1-SOLVE-AUTH-0001",
            "reservation_id": "RES-M1P0-C1-C00-EXP5R1-DC-0001" if is_dc else "RES-M1P0-C1-C00-EXP5R1-SOLVE-0001",
            "contract_summary": csum,
            "files": files,
            "jobs": [
                {
                    "id": job_id,
                    "job_kind": "DATACHECK" if is_dc else "SOLVE",
                    "execution_mode": "DATACHECK" if is_dc else "SOLVE",
                    "datacheck": "PK_C1_C00_EXP5R1_DONOR_DC.dat",
                    "input": inp_name,
                    "user_subroutine": uel_src.name,
                    "pbs": pbs_p.name,
                    "command": cmd,
                    "command_sha256": cmd_sha,
                    "cpus": 1,
                    "memory_gb": 16,
                    "walltime_hours": wall_h,
                    "queue": "entry_imfdfkmq",
                    "execution": "single-rank serial",
                    "mpi": False,
                    "smp": False,
                    "depends_on": [],
                    "max_submissions": 1,
                    "purpose": f"P0 Case 1 C00 Donor [{'DC' if is_dc else 'SOLVE'}]: {job_id}",
                }
            ],
        }
        return d, man

    dc_d, dc_man = _build_manifest(1)
    dc_mpath = dc_d / "M1_P0_C1_C00_EXP5R1_DONOR_DC_MANIFEST.json"
    dc_mpath.write_text(json.dumps(dc_man, indent=2) + "\n", encoding="utf-8")
    dc_man_sha = _sha256_file_lower(dc_mpath)

    sv_d, sv_man = _build_manifest(2)
    sv_man["predecessor_dc_job_id"] = "PK_C1_C00_EXP5R1_DONOR_DC"
    sv_man["predecessor_dc_manifest_sha256"] = dc_man_sha
    sv_mpath = sv_d / "M1_P0_C1_C00_EXP5R1_DONOR_MANIFEST.json"
    sv_mpath.write_text(json.dumps(sv_man, indent=2) + "\n", encoding="utf-8")
    sv_man_sha = _sha256_file_lower(sv_mpath)

    summary = {
        "schema": "P0_CASE1_C00_EXP5R1_PACKAGE_SUMMARY_V1",
        "execution_status": "NON_EXECUTABLE_DRAFT_PENDING_INDEPENDENT_REVIEW",
        "uel_source": EXP_V5_R1_REL,
        "uel_sha256": EXP_V5_R1_SHA256,
        "uel_anchor_sha256": EXP_V5_R1_ANCHOR,
        "deck_sha256": inp_sha.upper(),
        "canonical_mesh_sha256": dc_contract["mesh_sha256"],
        "obst_txt_sha256": dc_contract["contract_files"]["cb_obstacle_v1.txt"].upper(),
        "dc_manifest_path": str(dc_mpath.relative_to(REPO_ROOT)).replace("\\", "/"),
        "dc_manifest_sha256": dc_man_sha.upper(),
        "dc_pbs_path": str(dc_pbs.relative_to(REPO_ROOT)).replace("\\", "/"),
        "dc_pbs_sha256": dc_pbs_sha.upper(),
        "dc_reservation_id": "RES-M1P0-C1-C00-EXP5R1-DC-0001",
        "dc_command": dc_man["jobs"][0]["command"],
        "dc_command_sha256": dc_man["jobs"][0]["command_sha256"].upper(),
        "dc_cb_exec_mode_sha256": dc_contract["contract_files"]["cb_exec_mode_v3.txt"].upper(),
        "dc_cb_attempt_auth_sha256": dc_contract["contract_files"]["cb_attempt_auth_v1.txt"].upper(),
        "solve_manifest_path": str(sv_mpath.relative_to(REPO_ROOT)).replace("\\", "/"),
        "solve_manifest_sha256": sv_man_sha.upper(),
        "solve_pbs_path": str(sv_pbs.relative_to(REPO_ROOT)).replace("\\", "/"),
        "solve_pbs_sha256": sv_pbs_sha.upper(),
        "solve_reservation_id": "RES-M1P0-C1-C00-EXP5R1-SOLVE-0001",
        "solve_command": sv_man["jobs"][0]["command"],
        "solve_command_sha256": sv_man["jobs"][0]["command_sha256"].upper(),
        "solve_cb_exec_mode_sha256": sv_contract["contract_files"]["cb_exec_mode_v3.txt"].upper(),
        "solve_cb_attempt_auth_sha256": sv_contract["contract_files"]["cb_attempt_auth_v1.txt"].upper(),
    }
    sum_path = OUT_ROOT / "P0_CASE1_C00_EXP5R1_SUMMARY.json"
    sum_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
