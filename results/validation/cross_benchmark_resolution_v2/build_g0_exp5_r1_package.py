#!/usr/bin/env python3
"""Build distinct G0 R1 native qualification package (EXP_V5_R1 + U3 output channel).

Preserves historical G0_exp5_hanging_patch_q1 (1429252.mmaster02) and EXP_V5 (457CBAA0...)
completely untouched. Creates versioned G0_exp5_r1_hanging_patch_q1/{dc,solve} binding:
  - EXP_V5_R1 (40D3803C..., anchor 4668DEFB...) with ifort 2021.13 / Abaqus 2023
    libifcoremt.so.5 END=/ERR= EOF compatibility fixes (ILOAD_OBSTACLE, ICOPY_TEXT,
    IREAD_SNAPSHOT) and hash-before-OPEN(92) ordering.
  - PK_EXP5R1_PATCH_EQ_Q1.inp replacing inactive UR/UR3 output requests with active
    phase-field DOF 3 channel U3 (*NODE OUTPUT U; *NODE PRINT U1, U2, U3) and removing
    inactive N_RP DOF 1 BC warning, with 100% identical mesh, *EQUATION, material,
    *INITIAL CONDITIONS, and loading.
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
    / "models"
    / "pandey_kumar_mode1"
    / "329_agent6_c00_pipeline"
    / "A6_IRR_EXP_OBSTACLE_V1"
    / "run_irr_exp_obstacle_v1_matrix.py"
)

sys.path.insert(0, str(HERE))
import shared_deck_and_pkg_builder_v2 as bld  # noqa: E402

EXP_V5_R1_REL = "models/pandey_kumar_mode1/334_crossbench_committed_obstacle_v1/f42_mixed_uel_committed_obstacle_exp_v5_r1.for"
EXP_V5_R1_SHA256 = "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120"
EXP_V5_R1_ANCHOR = "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F"

OLD_G0_INP = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_hanging_patch_q1/dc/PK_EXP5_PATCH_EQ_Q1.inp"
OLD_G0_DC_MAN = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_hanging_patch_q1/dc/M1_EXP5_PATCH_EQ_Q1_DC_MANIFEST.json"
OUT_ROOT = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_hanging_patch_q1"


def _sha256_lower(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().lower()


def _sha256_file_lower(path: Path) -> str:
    return _sha256_lower(path.read_bytes())


def _load_a6():
    spec = importlib.util.spec_from_file_location("a6_mat_r1", str(A6_MAT))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_r1_deck(out_inp: Path) -> str:
    txt = OLD_G0_INP.read_text(encoding="utf-8")
    assert _sha256_file_lower(OLD_G0_INP).upper() == "E9FE59F0D4C61C242B03770A3F8CD21675A7FA9C7AC0EC35F8C7AA033EF3A3EA"
    replacements = [
        ("** Abaqus Input Deck - EXP_V5 (457CBAA0) Shared Method C",
         f"** Abaqus Input Deck - EXP_V5_R1 ({EXP_V5_R1_SHA256[:8]}) Shared Method C"),
        ("** Job Label: PK_EXP5_PATCH_EQ_Q1",
         "** Job Label: PK_EXP5R1_PATCH_EQ_Q1"),
        ("EXP_V5 Method C PK_EXP5_PATCH_EQ_Q1",
         "EXP_V5_R1 Method C PK_EXP5R1_PATCH_EQ_Q1"),
        ("N_TOP, 1, 1, 0.0\nN_RP, 1, 1, 0.0",
         "N_TOP, 1, 1, 0.0"),
        ("*NODE OUTPUT, NSET=N_PHYS\nU, UR",
         "*NODE OUTPUT, NSET=N_PHYS\nU"),
        ("*NODE PRINT, FREQ=1, NSET=N_PHYS\nU1, U2, UR3",
         "*NODE PRINT, FREQ=1, NSET=N_PHYS\nU1, U2, U3"),
    ]
    for old, new in replacements:
        assert old in txt, f"Expected pattern not found: {old!r}"
        txt = txt.replace(old, new)
    assert "UR3" not in txt and "U, UR" not in txt
    out_inp.parent.mkdir(parents=True, exist_ok=True)
    out_inp.write_bytes(txt.encode("utf-8"))
    return _sha256_file_lower(out_inp)


def parse_g0_mesh_and_bounds():
    # Reuse exact canonical 18-node, 10-quad mesh & D_LB_N from preserved G0 obstacle
    old_ob = (REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_hanging_patch_q1/dc/cb_obstacle_v1.txt").read_text(encoding="ascii").splitlines()
    i_lb0, i_lb1 = old_ob.index("BEGIND_LB"), old_ob.index("ENDOFD_LB")
    i_c0, i_c1 = old_ob.index("BEGINCONN"), old_ob.index("ENDOFCONN")
    bounds = []
    for ln in old_ob[i_lb0 + 1 : i_lb1]:
        nid, lb, ub = ln.split()
        bounds.append((int(nid), float(lb), float(ub)))
    elems = []
    for ln in old_ob[i_c0 + 1 : i_c1]:
        parts = [int(x) for x in ln.split()]
        elems.append((parts[0], parts[1], parts[2], parts[3:]))
    return bounds, elems


def write_r1_contracts(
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
    assert mesh_sha == "8209275C8D95D4AD1A07F2B7855C634521598823AA14E312480764BE45CD2D09"
    assert mod.hex16(ih2) == "D0BA01339D6B8AED"
    assert mod.hex16(ih3) == "AD3E4D5B94200FEB"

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


def main() -> int:
    uel_src = REPO_ROOT / EXP_V5_R1_REL
    assert _sha256_file_lower(uel_src).upper() == EXP_V5_R1_SHA256
    old_man = json.loads(OLD_G0_DC_MAN.read_text(encoding="utf-8"))
    ref_block = old_man["analytical_kinc1_reference"]
    bounds, elems = parse_g0_mesh_and_bounds()

    dc_dir = OUT_ROOT / "dc"
    sv_dir = OUT_ROOT / "solve"
    dc_dir.mkdir(parents=True, exist_ok=True)
    sv_dir.mkdir(parents=True, exist_ok=True)

    inp_name = "PK_EXP5R1_PATCH_EQ_Q1.inp"
    inp_sha = build_r1_deck(dc_dir / inp_name)
    shutil.copy2(dc_dir / inp_name, sv_dir / inp_name)
    assert _sha256_file_lower(sv_dir / inp_name) == inp_sha

    for d in (dc_dir, sv_dir):
        shutil.copy2(uel_src, d / uel_src.name)
        shutil.copy2(REPO_ROOT / bld.NOTIF_SH_REL, d / "job_notifications.sh")
        shutil.copy2(REPO_ROOT / bld.GUARD_PY_REL, d / "n2_execution_guard.py")

    dc_run_dir = "/scratchtemp/pr21vyci/runs/mode1_exp5r1_patch_eq_q1_dc"
    sv_run_dir = "/scratchtemp/pr21vyci/runs/mode1_exp5r1_patch_eq_q1_solve"

    dc_contract = write_r1_contracts(
        dc_dir,
        job_name="PK_EXP5R1_PATCH_EQ_Q1_DC",
        inp_sha256_upper=inp_sha.upper(),
        campaign_id="CROSSBENCH_EXP_V5_G0",
        operation_id="G0_EXP5_R1_HANGING_PATCH_Q1_DC",
        attempt_id="G0-EXP5R1-PATCH-DC-0001",
        auth_id="G0-EXP5R1-PATCH-DC-AUTH-0001",
        bounds=bounds,
        elems=elems,
    )
    sv_contract = write_r1_contracts(
        sv_dir,
        job_name="PK_EXP5R1_PATCH_EQ_Q1",
        inp_sha256_upper=inp_sha.upper(),
        campaign_id="CROSSBENCH_EXP_V5_G0",
        operation_id="G0_EXP5_R1_HANGING_PATCH_Q1_SOLVE",
        attempt_id="G0-EXP5R1-PATCH-SOLVE-0001",
        auth_id="G0-EXP5R1-PATCH-SOLVE-AUTH-0001",
        bounds=bounds,
        elems=elems,
    )

    dc_pbs = dc_dir / "submit_PK_EXP5R1_PATCH_EQ_Q1_DC.pbs"
    sv_pbs = sv_dir / "submit_PK_EXP5R1_PATCH_EQ_Q1.pbs"
    dc_pbs_sha = bld.write_exp_v5_pbs(
        dc_pbs,
        "PK_EXP5R1_PATCH_EQ_Q1",
        dc_run_dir,
        inp_name,
        uel_src.name,
        walltime_hours=1,
        reservation_id="RES-M1G0-EXP5R1-PATCH-DC-0001",
        datacheck=True,
        solve_job_for_dc="PK_EXP5R1_PATCH_EQ_Q1",
        emit_verify_datacheck=True,
        expected_inp_sha256=inp_sha.upper(),
        expected_uel_sha256=EXP_V5_R1_SHA256,
    )
    sv_pbs_sha = bld.write_exp_v5_pbs(
        sv_pbs,
        "PK_EXP5R1_PATCH_EQ_Q1",
        sv_run_dir,
        inp_name,
        uel_src.name,
        walltime_hours=1,
        reservation_id="RES-M1G0-EXP5R1-PATCH-SOLVE-0001",
        datacheck=False,
    )

    def _build_manifest(stage: int):
        is_dc = stage == 1
        d = dc_dir if is_dc else sv_dir
        job_id = "PK_EXP5R1_PATCH_EQ_Q1_DC" if is_dc else "PK_EXP5R1_PATCH_EQ_Q1"
        run_dir = dc_run_dir if is_dc else sv_run_dir
        pbs_p = dc_pbs if is_dc else sv_pbs
        pbs_sha = dc_pbs_sha if is_dc else sv_pbs_sha
        csum = dc_contract if is_dc else sv_contract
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
            "batch_name": "M1_EXP5R1_PATCH_EQ_Q1_DC" if is_dc else "M1_EXP5R1_PATCH_EQ_Q1",
            "scientific_scope": "MODE1",
            "technical_stage": "G0_EXP5_PATCH_EQ_Q1_QUALIFICATION",
            "campaign_id": "CROSSBENCH_EXP_V5_G0",
            "operation_id": "G0_EXP5_R1_HANGING_PATCH_Q1_DC" if is_dc else "G0_EXP5_R1_HANGING_PATCH_Q1_SOLVE",
            "g0_qualification_contract": (
                "EXP_V5_R1_G0_PATCH_DC_EXACT_BINDING_V1" if is_dc else "EXP_V5_R1_G0_PATCH_SOLVE_EXACT_BINDING_V1"
            ),
            "stage": stage,
            "stage_kind": "HOLD_DATACHECK" if is_dc else "PATCH_SOLVE",
            "stage_job_name": job_id,
            "remote_run_dir": run_dir,
            "max_submissions": 1,
            "automatic_retry": False,
            "purpose": (
                f"Gate G0 R1 [{'DC' if is_dc else 'SOLVE'}]: EXP_V5_R1 ({EXP_V5_R1_SHA256[:8]}) 2:1 FIX-13 hanging *EQUATION + nonzero d_lb=0.50 patch (corrects 1429252 ifort/libifcoremt unit-92 EOF ABI & U3 output channel)"
            ),
            "acceptance": (
                "AC-G0R1-1: Separate Stage-1 datacheck Exit 0 & ANALYSIS DATACHECK COMPLETE with EXP_V5_R1 40D3803C and A6-EXP_V1 obstacle authenticated; AC-G0R1-2: Zero inactive UR3/N_RP DOF-1 warnings (phase field DOF 3 extracted via U3); AC-G0R1-3: Distinct PKG312_R2_N2_DATACHECK_RECEIPT_V1 passed=true"
                if is_dc
                else "AC-G0R1-4: Stage-2 SOLVE Exit 0 after verified Stage-1 PK_EXP5R1_PATCH_EQ_Q1_DC acceptance; AC-G0R1-5: KINC=1 degraded RF2 within +/-1% of analytical reference 0.242812 kN (vs uncracked 0.485744 kN); AC-G0R1-6: Every accepted increment (FREQ=1) verifies 0<=U3<=1, min_dd>=-1e-7, D_LB_N obstacle, 6 hanging *EQUATION residuals<=1e-12, mechanical/phase residuals & work-energy balance"
            ),
            "acceptance_criteria": (
                [
                    "AC-G0R1-1: Separate Stage-1 datacheck Exit 0 & ANALYSIS DATACHECK COMPLETE with EXP_V5_R1 40D3803C and A6-EXP_V1 obstacle authenticated",
                    "AC-G0R1-2: Zero inactive UR3/N_RP DOF-1 warnings (phase field DOF 3 extracted via U3)",
                    "AC-G0R1-3: Distinct PKG312_R2_N2_DATACHECK_RECEIPT_V1 passed=true",
                ]
                if is_dc
                else [
                    "AC-G0R1-4: Stage-2 SOLVE Exit 0 after verified Stage-1 PK_EXP5R1_PATCH_EQ_Q1_DC acceptance",
                    "AC-G0R1-5: KINC=1 degraded RF2 within +/-1% of analytical reference 0.242812 kN (vs uncracked 0.485744 kN)",
                    "AC-G0R1-6: Every accepted increment (FREQ=1) verifies 0<=U3<=1, min_dd>=-1e-7, D_LB_N obstacle, 6 hanging *EQUATION residuals<=1e-12, mechanical/phase residuals & work-energy balance",
                ]
            ),
            "uel_source": EXP_V5_R1_REL,
            "uel_sha256": EXP_V5_R1_SHA256,
            "uel_content_anchor_sha256": EXP_V5_R1_ANCHOR,
            "launched_deck_sha256": inp_sha.upper(),
            "canonical_mesh_sha256": csum["mesh_sha256"],
            "nphys": 10,
            "nnode": 18,
            "schema": "A6CBSTATE_v3",
            "marker_bytes": 4,
            "attempt_id": "G0-EXP5R1-PATCH-DC-0001" if is_dc else "G0-EXP5R1-PATCH-SOLVE-0001",
            "auth_id": "G0-EXP5R1-PATCH-DC-AUTH-0001" if is_dc else "G0-EXP5R1-PATCH-SOLVE-AUTH-0001",
            "reservation_id": "RES-M1G0-EXP5R1-PATCH-DC-0001" if is_dc else "RES-M1G0-EXP5R1-PATCH-SOLVE-0001",
            "supersedes_failed_attempt": {
                "pbs_job_id": "1429252.mmaster02",
                "job": "PK_EXP5_PATCH_EQ_Q1_DC",
                "reservation_id": "RES-M1G0-EXP5-PATCH-DC-0001",
                "exit_status": 1,
                "failure_forensics": "results/validation/cross_benchmark_resolution_v2/native_g0_1429252_failure_evidence/G0_1429252_FAILURE_FORENSICS.json",
            },
            "analytical_kinc1_reference": ref_block,
            "contract_summary": csum,
            "files": files,
            "jobs": [
                {
                    "id": job_id,
                    "job_kind": "DATACHECK" if is_dc else "SOLVE",
                    "execution_mode": "DATACHECK" if is_dc else "SOLVE",
                    "datacheck": "PK_EXP5R1_PATCH_EQ_Q1_DC.dat",
                    "input": inp_name,
                    "user_subroutine": uel_src.name,
                    "pbs": pbs_p.name,
                    "command": cmd,
                    "command_sha256": cmd_sha,
                    "cpus": 1,
                    "memory_gb": 16,
                    "walltime_hours": 1,
                    "queue": "entry_imfdfkmq",
                    "execution": "single-rank serial",
                    "mpi": False,
                    "smp": False,
                    "depends_on": [],
                    "max_submissions": 1,
                    "purpose": f"Gate G0 R1 [{'DC' if is_dc else 'SOLVE'}]: {job_id}",
                }
            ],
        }
        return d, man

    dc_d, dc_man = _build_manifest(1)
    dc_mpath = dc_d / "M1_EXP5R1_PATCH_EQ_Q1_DC_MANIFEST.json"
    dc_mpath.write_text(json.dumps(dc_man, indent=2) + "\n", encoding="utf-8")
    dc_man_sha = _sha256_file_lower(dc_mpath)

    sv_d, sv_man = _build_manifest(2)
    sv_man["predecessor_dc_job_id"] = "PK_EXP5R1_PATCH_EQ_Q1_DC"
    sv_man["predecessor_dc_manifest_sha256"] = dc_man_sha
    sv_mpath = sv_d / "M1_EXP5R1_PATCH_EQ_Q1_MANIFEST.json"
    sv_mpath.write_text(json.dumps(sv_man, indent=2) + "\n", encoding="utf-8")
    sv_man_sha = _sha256_file_lower(sv_mpath)

    summary = {
        "uel_sha256": EXP_V5_R1_SHA256,
        "uel_anchor_sha256": EXP_V5_R1_ANCHOR,
        "deck_sha256": inp_sha.upper(),
        "obst_txt_sha256": dc_contract["contract_files"]["cb_obstacle_v1.txt"].upper(),
        "dc_manifest_sha256": dc_man_sha.upper(),
        "dc_pbs_sha256": dc_pbs_sha.upper(),
        "dc_cb_exec_mode_sha256": dc_contract["contract_files"]["cb_exec_mode_v3.txt"].upper(),
        "dc_cb_attempt_auth_sha256": dc_contract["contract_files"]["cb_attempt_auth_v1.txt"].upper(),
        "solve_manifest_sha256": sv_man_sha.upper(),
        "solve_pbs_sha256": sv_pbs_sha.upper(),
        "solve_cb_exec_mode_sha256": sv_contract["contract_files"]["cb_exec_mode_v3.txt"].upper(),
        "solve_cb_attempt_auth_sha256": sv_contract["contract_files"]["cb_attempt_auth_v1.txt"].upper(),
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
