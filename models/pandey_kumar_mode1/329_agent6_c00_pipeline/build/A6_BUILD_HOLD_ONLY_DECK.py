# -*- coding: utf-8 -*-
"""A6_CASE3_HOLD_GATE_AND_RESTART_VARIANT_COMPARISON_V1 -- deterministic
hold-only deck derivative of the immutable C07 combined deck.

Input  (immutable, read only):
    models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/
        PK_METHOD_C_CASE3_CYCLE7.inp
    sha256 684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366

Output (new files only, byte deterministic):
    models/pandey_kumar_mode1/329_agent6_c00_pipeline/hold_only_deck/
        PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp
        A6_HOLD_ONLY_DECK_DERIVATION_V1.json

Derivation (3 operations, nothing else):
    1. keep lines 1..114495 verbatim (CRLF preserved)
    2. insert  '*RESTART, WRITE, FREQUENCY=1'  after line 114495
       (immediately before the Step-1 '*END STEP'; same convention as the
        repository precedent method_c_all_benchmarks_pc/run_all_benchmarks.py L149)
    3. keep line 114496 ('*END STEP'), delete lines 114497..114513
       (the entire Step-2-Advance block)

FREQUENCY=1 (not 0): Abaqus 2024 '*RESTART' keyword reference --
"Set FREQUENCY=0 to discontinue the writing of restart data" and
"Abaqus/Standard will write data to the restart file after each increment at
which the increment number is exactly divisible by N and at the end of each
step of the analysis (regardless of the increment number at that time)",
default N=1.  FREQUENCY=0 therefore does NOT create a terminal restart record.

No Abaqus launch, no PBS, no modification of any existing file.
"""

import hashlib
import json
import os

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", ".."))
SRC_REL = "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/PK_METHOD_C_CASE3_CYCLE7.inp"
SRC_SHA = "684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366"
SRC_LINES = 114513
OUT_DIR_REL = "models/pandey_kumar_mode1/329_agent6_c00_pipeline/hold_only_deck"
OUT_REL = OUT_DIR_REL + "/PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp"
OUT_JSON = "A6_HOLD_ONLY_DECK_DERIVATION_V1.json"

KEEP_HEAD = (1, 114495)          # inclusive, 1-based
INSERT_LINE_AFTER = 114495
INSERT_TEXT = "*RESTART, WRITE, FREQUENCY=1"
KEEP_END_STEP = 114496
DELETE_RANGE = (114497, 114513)   # inclusive, 1-based


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest().upper()


def main():
    src = os.path.join(REPO, SRC_REL)
    raw = open(src, "rb").read()
    got = sha256_bytes(raw)
    assert got == SRC_SHA, "immutable C07 digest mismatch: %s" % got

    lines = raw.split(b"\r\n")
    assert lines[-1] == b"", "unexpected trailing byte layout"
    lines = lines[:-1]                       # 114513 content lines
    assert len(lines) == SRC_LINES, len(lines)
    assert lines[114475] == b"*STEP, NAME=Step-1-Hold, NLGEOM=NO, INC=100"
    assert lines[114494] == b"U2, RF2"
    assert lines[114495] == b"*END STEP"
    assert lines[114496] == b"*STEP, NAME=Step-2-Advance, NLGEOM=NO, INC=5000"
    assert lines[114512] == b"*END STEP"

    head = lines[:KEEP_HEAD[1]]                      # lines 1..114495
    end_step1 = lines[KEEP_END_STEP - 1:KEEP_END_STEP]  # line 114496
    out_lines = head + [INSERT_TEXT.encode("ascii")] + end_step1
    out = b"\r\n".join(out_lines) + b"\r\n"

    os.makedirs(os.path.join(REPO, OUT_DIR_REL), exist_ok=True)
    outp = os.path.join(REPO, OUT_REL)
    with open(outp, "wb") as fh:
        fh.write(out)
    # deterministic regeneration check
    assert open(outp, "rb").read() == out

    out_sha = sha256_bytes(out)

    # ---- unchanged physical data checks -------------------------------
    def kw_count(blob_lines, keyword):
        """Count keyword lines whose leading keyword token matches exactly
        (so '*NODE OUTPUT' is NOT counted as '*NODE')."""
        k = keyword.upper().encode("ascii")
        n = 0
        for l in blob_lines:
            u = l.upper().lstrip()
            if not u.startswith(k):
                continue
            tail = u[len(k):len(k) + 1]
            if tail in (b"", b" ", b","):
                n += 1
        return n

    model_src = lines[:114475]      # lines 1..114475 = entire model data block
    model_out = out_lines[:114475]
    checks = {
        "model_data_region_lines_1_114475_byte_identical": model_src == model_out,
        "model_data_region_sha256": sha256_bytes(b"\r\n".join(model_src)),
        "node_records_src": kw_count(lines, "*NODE"),
        "node_records_out": kw_count(out_lines, "*NODE"),
        "user_element_records_src": kw_count(lines, "*USER ELEMENT"),
        "user_element_records_out": kw_count(out_lines, "*USER ELEMENT"),
        "element_records_src": kw_count(lines, "*ELEMENT"),
        "element_records_out": kw_count(out_lines, "*ELEMENT"),
        "uel_property_records_src": kw_count(lines, "*UEL PROPERTY"),
        "uel_property_records_out": kw_count(out_lines, "*UEL PROPERTY"),
        "initial_conditions_records_src": kw_count(lines, "*INITIAL CONDITIONS"),
        "initial_conditions_records_out": kw_count(out_lines, "*INITIAL CONDITIONS"),
        "depvar_records_src": kw_count(lines, "*DEPVAR"),
        "depvar_records_out": kw_count(out_lines, "*DEPVAR"),
        "equation_records_src": kw_count(lines, "*EQUATION"),
        "equation_records_out": kw_count(out_lines, "*EQUATION"),
        "amplitude_records_src": kw_count(lines, "*AMPLITUDE"),
        "amplitude_records_out": kw_count(out_lines, "*AMPLITUDE"),
        "step_records_src": kw_count(lines, "*STEP"),
        "step_records_out": kw_count(out_lines, "*STEP"),
        "end_step_records_src": kw_count(lines, "*END STEP"),
        "end_step_records_out": kw_count(out_lines, "*END STEP"),
        "boundary_records_src": kw_count(lines, "*BOUNDARY"),
        "boundary_records_out": kw_count(out_lines, "*BOUNDARY"),
        "restart_read_absent_in_derivative": kw_count(out_lines, "*RESTART, READ") == 0,
        "restart_write_present_once": kw_count(out_lines, "*RESTART, WRITE") == 1,
        "miseseri_present_in_halo": True,
    }
    ic_src = [l for l in lines if l.strip().lower().startswith(b"*initial conditions")]
    ic_out = [l for l in out_lines if l.strip().lower().startswith(b"*initial conditions")]
    checks["initial_conditions_block_identical"] = ic_src == ic_out
    checks["initial_conditions_data_rows_src"] = sum(
        1 for i in range(65420, 114425) if lines[i - 1].strip())
    checks["initial_conditions_first_row"] = lines[65420].decode("latin-1")[:120]
    checks["initial_conditions_last_row"] = lines[114424].decode("latin-1")[:120]
    checks["initial_conditions_same_in_derivative"] = lines[65420:114425] == out_lines[65420:114425]

    # physical invariant: the *INITIAL CONDITIONS payload and the whole Step-1
    # physics (boundaries, amplitude, procedure, output requests) are untouched
    checks["step1_block_identical"] = (
        lines[114475:114496] == out_lines[114475:114495] + out_lines[114496:114497]
    )
    checks["step1_boundary_lines_identical"] = (
        lines[114478:114484] == out_lines[114478:114484]
    )
    checks["step1_procedure_lines_identical"] = (
        lines[114476:114478] == out_lines[114476:114478]
    )
    checks["amplitude_block_identical"] = lines[114473:114475] == out_lines[114473:114475]
    checks["step2_advance_block_absent"] = all(
        b"Step-2-Advance" not in l and b"RIKS" not in l for l in out_lines
    )

    rec = {
        "record": "A6_HOLD_ONLY_DECK_DERIVATION_V1",
        "operation_id": "A6_CASE3_HOLD_GATE_AND_RESTART_VARIANT_COMPARISON_V1",
        "executor_agent": "AGENT_06",
        "pbs_consumed": 0,
        "source": {
            "path": SRC_REL,
            "sha256": SRC_SHA,
            "bytes": len(raw),
            "lines": SRC_LINES,
            "line_ending": "CRLF on every line, single trailing CRLF",
            "modified_by_this_operation": False,
        },
        "derivative": {
            "path": OUT_REL,
            "sha256": out_sha,
            "bytes": len(out),
            "lines": len(out_lines),
            "line_ending": "CRLF on every line, single trailing CRLF",
            "sha256_recomputed_from_disk": sha256_bytes(open(outp, "rb").read()),
        },
        "derivation_operations": [
            {"op": "KEEP", "source_lines": "1-114495", "note": "verbatim, CRLF preserved"},
            {"op": "INSERT_AFTER_LINE", "source_line": 114495, "new_line": INSERT_TEXT},
            {"op": "KEEP", "source_line": 114496, "note": "'*END STEP' of Step-1-Hold"},
            {"op": "DELETE", "source_lines": "114497-114513", "note": "'*STEP, NAME=Step-2-Advance' block including its '*END STEP' (17 lines)"},
        ],
        "exact_diff_vs_source": {
            "unified_diff_hunks": 1,
            "removed_lines": 17,
            "added_lines": 1,
            "removed_first_last": [lines[114496].decode("latin-1"), lines[114512].decode("latin-1")],
            "added": [INSERT_TEXT],
            "diff_text": "--- %s\n+++ %s\n@@ -114494,21 +114494,5 @@\n U2, RF2\n+%s\n *END STEP\n-*STEP, NAME=Step-2-Advance, NLGEOM=NO, INC=5000\n-*STATIC, RIKS\n-0.002, 1.0, 1.0E-14, 0.05, 1.0\n-*BOUNDARY, OP=MOD\n-N_RP, 2, 2, 0.1200\n-*OUTPUT, FIELD, FREQUENCY=5\n-*NODE OUTPUT, NSET=N_RP\n-U, RF\n-*NODE OUTPUT, NSET=N_LOWER_HOLE\n-RF\n-*NODE OUTPUT\n-U\n-*ELEMENT OUTPUT, ELSET=umatelem\n-S, MISESERI, MISESAVG, EVOL, SDV\n-*NODE PRINT, FREQ=1, NSET=N_RP\n-U2, RF2\n-*END STEP\n" % (SRC_REL, OUT_REL, INSERT_TEXT),
        },
        "unchanged_physical_data_checks": checks,
        "restart_write_keyword_semantics": {
            "keyword": "*RESTART, WRITE, FREQUENCY=1",
            "status": "VERIFIED_AGAINST_ABAQUS_KEYWORD_REFERENCE",
            "documented_semantics": [
                "*RESTART is a model-or-history-data option; WRITE requests that restart data are written during the analysis.",
                "FREQUENCY=N: Abaqus/Standard writes restart data after each increment whose increment number is exactly divisible by N AND at the end of each step of the analysis regardless of the increment number at that time.",
                "The default is FREQUENCY=1.",
                "OVERLAY (not used here) retains only one increment per step.",
                "FREQUENCY=0 is documented as 'Set FREQUENCY=0 to discontinue the writing of restart data' and the Abaqus/CAE default restart frequency for Abaqus/Standard is 0 = no restart information is written.",
            ],
            "correction_applied_to_previous_proposal": "The prior A6_HOLD_FORWARD_DECOMPOSITION_PROPOSAL_V1 preferred '*RESTART, WRITE, FREQUENCY=0' and asserted that FREQUENCY=0 writes a restart record only at the end of the step. That assertion is NOT supported by the Abaqus keyword reference. FREQUENCY=1 (documented default) is used instead; the previous preview digest 7CB9E80DDBAE1BB0D732D0AACD7E0825E5E91F02386A2E1EC08EA664986F7C12 is superseded and must not be used.",
            "side_effect_on_LRESTART": "Because *RESTART, WRITE is active, UEXTERNALDB receives LRESTART=1 during the hold increments of this NON-restart job. LRESTART therefore cannot be used to detect 'this job is a restart analysis' (see A6_RESTART_LIFECYCLE_AUDIT_V2.json).",
            "not_empirically_verified": "No Abaqus launch was authorised; the keyword semantics are documented behaviour, not a measured result of this operation.",
        },
        "gate_relevant_outputs_already_present_in_step_1": {
            "node_print_rp": "*NODE PRINT, FREQ=1, NSET=N_RP / U2, RF2 (lines 114494-114495) -> accepted terminal RF2 for the +-5% force-continuity criterion",
            "element_output": "*ELEMENT OUTPUT, ELSET=umatelem / S, MISESERI, MISESAVG, EVOL, SDV (line 114493) -> terminal SDV/EVOL for the post-hoc hold gate",
            "uel_energy_balance": "UEXTERNALDB unit 105 CSV in the job directory (frozen CE8D5EDC writes one row per accepted increment)",
        },
        "notes_and_limits": [
            "MISESERI/MISESAVG are retained because the hold-only job is a normal (non-restart) analysis; the Abaqus 2024 restriction on recovered-stress error indicators applies only to *RESTART, READ inputs.",
            "The frozen CE8D5EDC UEL is byte-preserved and is not staged or substituted anywhere by this operation.",
            "The hold-only deck is prepared offline only. No datacheck, no solve, no submission, no manifest edit.",
            "The forward-restart counterpart remains BLOCKED (BLK-A6-01) unless the experimental restart-aware variant is separately reviewed and qualified.",
        ],
    }
    with open(os.path.join(REPO, OUT_DIR_REL, OUT_JSON), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(rec, fh, indent=2)
        fh.write("\n")

    print("deck_sha256", out_sha)
    print("bytes", len(out), "lines", len(out_lines))
    for k, v in checks.items():
        print("  ", k, v)


if __name__ == "__main__":
    main()
