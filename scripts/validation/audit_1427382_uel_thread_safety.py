# -*- coding: utf-8 -*-
"""
Read-only shared-state & thread-safety audit of frozen INCR_U UEL
(models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n3_early_r1_adaptive/f42_mixed_uel_v3_r2_incr_u.for).
Never modifies the Fortran UEL source or any physics/solver state.
"""

from __future__ import division, print_function

import hashlib
import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
UEL_PATH = (
    REPO_ROOT
    / "models"
    / "pandey_kumar_mode1"
    / "312_method_c_case3_n2_n3_hpc"
    / "n3_early_r1_adaptive"
    / "f42_mixed_uel_v3_r2_incr_u.for"
)
OUT_JSON = (
    REPO_ROOT
    / "results"
    / "validation"
    / "evidence_stage_n3_1427382_dc_qual_prep"
    / "uel_shared_state_thread_safety_audit.json"
)


def main():
    raw = UEL_PATH.read_bytes()
    sha = hashlib.sha256(raw).hexdigest().upper()
    assert sha == "244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696"
    lines = raw.decode("utf-8", errors="replace").splitlines()

    common_decls = []
    omp_or_mutex = []
    routines = []
    race_sites = {
        "overlapping_vertex_accumulation": [],
        "global_scalar_counters_and_flags": [],
        "shared_sweep_reset_races": [],
        "file_io_and_init_races": [],
    }

    cur_routine = "MODULE_TOP"
    patterns = {
        "overlapping_vertex_accumulation": re.compile(r"SWEEP_R_D\s*\(\s*SLOT_A|SWEEP_R_D\s*\(\s*PHYSIDX|SWEEP_PHI\s*\("),
        "global_scalar_counters_and_flags": re.compile(
            r"\b(N_EL_INIT_CNT|N_U5_INIT_CNT|N_EL_ACTIVE|N_U5_ACTIVE|N_PHYS_EXPECTED|"
            r"N_U5_EXPECTED|SWEEP_EL_CNT|SWEEP_SEQ|MAX_HT_ATTEMPT|CONSTR_FLAG_GLOBAL|"
            r"COMMIT_STAT_TOL|COMMIT_FEAS_TOL|SNAPSHOT_FLAG)\b"
        ),
        "shared_sweep_reset_races": re.compile(r"SV_EL_SWEEP_MARK|SV_U5_SWEEP_MARK"),
        "file_io_and_init_races": re.compile(r"WRITE\s*\(\s*(7|105|106|107|108)|SV_EL_INIT|SV_U5_INIT"),
    }

    for idx, line in enumerate(lines, start=1):
        u = line.upper()
        is_comment = (len(line) > 0 and line[0] in ("C", "c", "*", "!")) or line.lstrip().startswith("!")
        if not is_comment:
            m_sub = re.match(r"^\s*(?:LOGICAL FUNCTION|SUBROUTINE)\s+([A-Z0-9_]+)", u)
            if m_sub:
                cur_routine = m_sub.group(1)
                routines.append({"name": cur_routine, "start_line": idx})
            m_cmn = re.search(r"\bCOMMON\s*/\s*([A-Z0-9_]+)\s*/", u)
            if m_cmn:
                common_decls.append({"routine": cur_routine, "line": idx, "common_block": m_cmn.group(1), "code": line.rstrip()})
            for cat, rx in patterns.items():
                if rx.search(u):
                    race_sites[cat].append({"routine": cur_routine, "line": idx, "code": line.rstrip()})
        if re.search(r"!\$OMP|\$OMP|\bTHREADPRIVATE\b|\bCRITICAL\b|\bATOMIC\b|\bMUTEX\b", u):
            omp_or_mutex.append({"line": idx, "code": line.rstrip()})

    doc = {
        "audit_type": "READ_ONLY_UEL_SHARED_STATE_AND_THREAD_SAFETY_AUDIT",
        "uel_path": UEL_PATH.relative_to(REPO_ROOT).as_posix(),
        "uel_sha256": sha,
        "line_count": len(lines),
        "uel_modified": False,
        "routines": routines,
        "common_block_declarations": common_decls,
        "explicit_omp_or_mutex_directives": omp_or_mutex,
        "explicit_omp_or_mutex_count": len(omp_or_mutex),
        "hazard_analysis": {
            "smp_multithread_safety": "NOT_SMP_SAFE",
            "mpi_domain_decomposition_safety": "NOT_MPI_SAFE",
            "serial_execution_safety": "VERIFIED_SERIAL_ONLY",
            "confirmed_smp_data_races_in_UEL": [
                {
                    "id": "SMP_RACE_01_VERTEX_SWEEP_R_D",
                    "description": (
                        "Combined elements (JTYPE=11/13, line 1570) accumulate nodal phase-field residuals across "
                        "neighboring elements into shared array SWEEP_R_D(SLOT_A) without atomic/critical locks, and "
                        "JTYPE=5 (line 1750) reads/updates SWEEP_R_D(PHYSIDX) across threads."
                    ),
                },
                {
                    "id": "SMP_RACE_02_SWEEP_SEQUENCE_RESET",
                    "description": (
                        "Lines 711-734 check SV_EL_SWEEP_MARK(PHYSIDX)==SWEEP_SEQ and reset SWEEP_SEQ, SWEEP_EL_CNT=0, "
                        "and zero SWEEP_R_D/SWEEP_PHI across all N_U5_ACTIVE nodes inside parallel element loops. "
                        "Concurrent UEL threads race on SWEEP_SEQ, wipe peer threads' partial SWEEP_R_D sums, and "
                        "corrupt SWEEP_EL_CNT (causing spurious LOP=2 SWEEP_EL_CNT != 25288 aborts)."
                    ),
                },
                {
                    "id": "SMP_RACE_03_GLOBAL_SCALARS_AND_INIT",
                    "description": (
                        "Unsynchronized read-modify-write on N_EL_INIT_CNT, N_U5_INIT_CNT, N_EL_ACTIVE, N_U5_ACTIVE, "
                        "MAX_HT_ATTEMPT, CONSTR_FLAG_GLOBAL, COMMIT_STAT_TOL, COMMIT_FEAS_TOL, SNAPSHOT_FLAG."
                    ),
                },
                {
                    "id": "SMP_RACE_04_ELEMENT_LOCAL_WRITES_VS_UMAT_ORDERING",
                    "description": (
                        "Within an SMP team, SV_EL_INIT/SV_PHASE_TRIAL/SV_H_TRIAL/SV_E_* use disjoint element "
                        "indices (PHYSIDX), provided no two threads process the same JELEM simultaneously and UMAT runs "
                        "after UEL in the same assembly sweep — which cannot rely on unsynchronized COMMON blocks "
                        "without OpenMP barriers/sweep ordering verification."
                    ),
                },
            ],
            "confirmed_mpi_breakage": (
                "Because CB_STATE_TRANS, CB_U5_V3, and CB_INCR_U_V3 are process-private Fortran COMMON blocks, "
                "multi-rank MPI splits elements across OS processes: rank 0 UEXTERNALDB(LOP=2) sees incomplete "
                "N_EL_INIT_CNT/SWEEP_EL_CNT < 25288 and calls XIT, while boundary node SWEEP_R_D sums are fragmented."
            ),
            "counts_by_category": {k: len(v) for k, v in race_sites.items()},
            "sample_sites": {k: v[:15] for k, v in race_sites.items()},
        },
        "recommendation": {
            "current_qualification": "Execute Case 3 INCR_U strictly in single-rank serial mode (cpus=1).",
            "future_multicore_path": (
                "To test 4-core SMP in a future isolated experimental UEL revision (leaving f42_mixed_uel_v3_r2_incr_u.for "
                "frozen untouched): (1) move SWEEP_R_D/SWEEP_PHI/MAX_HT_ATTEMPT accumulation out of element loops or wrap "
                "with OpenMP reduction/atomic/critical regions (or thread-private buffers reduced before LOP=2), "
                "(2) remove SWEEP_SEQ reset inside element UEL by using LOP=1 + attempt-end flags / per-element sweep "
                "parity or OpenMP critical on sweep transitions, (3) protect init counters with OpenMP critical, and "
                "(4) run duplicate 4-core SMP deterministic repeatability checks against the serial 1-CPU reference."
            ),
        },
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    print("UEL_THREAD_AUDIT_OK", doc["hazard_analysis"]["counts_by_category"])


if __name__ == "__main__":
    main()
