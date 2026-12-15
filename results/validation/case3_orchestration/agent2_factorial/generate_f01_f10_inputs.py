# -*- coding: utf-8 -*-
"""
generate_f01_f10_inputs.py -- Agent 2 (factorial causal), OFFLINE deck generation.

0 PBS. No Abaqus, no bridge, no HPC. Writes ONLY:
  - models/pandey_kumar_mode1/326_case3_factorial_p1/f01_* and f10_* prep files
  - results/validation/case3_orchestration/agent2_factorial/ (this script's record + diffs)

F01 (A0B1): surgical clone of the historical F00 deck
  (results/validation/case3_c22_parallel_investigation/PK_METHOD_C_CASE3_CYCLE22.inp,
   sha256 705430A5...). ONLY the *INITIAL CONDITIONS, TYPE=SOLUTION* history tokens change:
  quad GP slots 5..8, 9..12, 16 (1-based SVARS) := parent-max (element max over 4 GPs) replicated;
  tri slots := ht (SINGLE donor value, defect-fixed; historical deck carries ht/3 -- documented deviation).
  Every other byte (nodes, elements, d-tokens, deg, steps, BCs) is copied verbatim, so the
  historical recip_d (provenance NOT reproducible from the authenticated NPZ -- see audit) is
  preserved exactly. This is the ONLY construction that keeps F01-vs-F00 single-variable.

F10 (A1B0): assembled with the orchestrator's assemble_coupled_deck on the F11 physical mesh
  (phys sha256 CB5DA6CB...), recip_d/recip_u/donor from the F11 make (P1_F11_transferred_fields.npz,
  verbatim), GP history = h_B0_vals from the same NPZ (the orchestrator convex-clamp B0 operator
  output recorded at F11 make; independently reproduced offline to <=2.5e-04 -- 3 GPs differ by
  <=2.5e-04 from a fresh orchestrator run, documented; the NPZ array is used verbatim so that
  F10-vs-F11 differs ONLY in GP history values, bit-exactly as recorded).
  Controls identical to F11 deck by construction (assemble_coupled_deck, cycle_idx=22,
  donor_u2=0.27179256081581116 -> %.4f = 0.2718, target 0.2818).
  Verification included: assembling F11 (B1 values) reproduces the shipped F11 deck byte-for-byte.

Semantic diffs (token-level) F11-vs-F10 and F00-vs-F01 are computed and written as .txt + JSON stats.
Also writes f01_/f10_ transferred-fields NPZ arrays (manifest-ready for later executed-copy staging;
NOT submitted).
"""
from __future__ import division, print_function

import hashlib
import importlib.util
import json
import os
import sys
import time

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", ".."))
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PREP_DIR = os.path.join(ROOT, "models", "pandey_kumar_mode1", "326_case3_factorial_p1")

DONOR_NPZ = os.path.join(ROOT, "results", "validation", "case3_c22_parallel_investigation",
                         "case3_cycle21_authenticated_donor.npz")
AUDIT21 = os.path.join(ROOT, "docs", "supervisor_reports", "2026-12-14_case3_method_c_detailed",
                       "data", "cycle21_audit.npz")
DECK_F00 = os.path.join(ROOT, "results", "validation", "case3_c22_parallel_investigation",
                        "PK_METHOD_C_CASE3_CYCLE22.inp")
F11_PREP = os.path.join(PREP_DIR, "prep_p1_f11")
DECK_F11 = os.path.join(F11_PREP, "PK_METHOD_C_CASE3_P1_F11.inp")
PHYS_F11 = os.path.join(F11_PREP, "PK_METHOD_C_CASE3_P1_F11_PHYS.inp")
NPZ_F11 = os.path.join(F11_PREP, "P1_F11_transferred_fields.npz")
ORCH_PATH = os.path.join(ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3",
                         "case3_single_job_orchestrator.py")
UEL_290 = os.path.join(ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "f42_mixed_uel.for")

OUT_F01_DECK = os.path.join(PREP_DIR, "f01_PK_METHOD_C_CASE3_P1_F01.inp")
OUT_F10_DECK = os.path.join(PREP_DIR, "f10_PK_METHOD_C_CASE3_P1_F10.inp")
OUT_F01_NPZ = os.path.join(PREP_DIR, "f01_transferred_fields.npz")
OUT_F10_NPZ = os.path.join(PREP_DIR, "f10_transferred_fields.npz")
OUT_RECORD = os.path.join(SCRIPT_DIR, "F01_F10_PREPARATION_RECORD.json")
OUT_DIFF_F00_F01 = os.path.join(SCRIPT_DIR, "semantic_diff_F00_vs_F01.txt")
OUT_DIFF_F11_F10 = os.path.join(SCRIPT_DIR, "semantic_diff_F11_vs_F10.txt")
SCRATCH_REPLICA = os.path.join(SCRIPT_DIR, "_f11_replica_check.inp")

DONOR_U2_EXACT = 0.27179256081581116
TARGET_U2 = 0.2818
KRES = 1.0e-7


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def load_orchestrator():
    spec = importlib.util.spec_from_file_location("orchestrator_290", ORCH_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def fmt_tokens(eid, vals):
    """Orchestrator SOLUTION card formatting (assemble_coupled_deck L869-871), eid-prefixed."""
    card1 = "%8d, " % eid + ", ".join("%14.7e" % v for v in vals[:7])
    card2 = "  " + ", ".join("%14.7e" % v for v in vals[7:15])
    card3 = "  " + ", ".join("%14.7e" % v for v in vals[15:18])
    return card1, card2, card3


def parse_solution_block(lines):
    """Return (sol_start_idx, {eid: (sv_array, line_idx_of_card1)}). Strict 3-line cards."""
    i0 = next(i for i, l in enumerate(lines) if l.startswith("*INITIAL CONDITIONS, TYPE=SOLUTION"))
    sol = {}
    i = i0 + 1
    while i < len(lines) and not lines[i].startswith("*"):
        toks = [t.strip() for t in lines[i].split(",")]
        eid = int(toks[0])
        vals = [float(t) for t in toks[1:]]
        for j in (1, 2):
            t2 = [t.strip() for t in lines[i + j].split(",") if t.strip() != ""]
            vals += [float(t) for t in t2]
        assert len(vals) == 18, (eid, len(vals))
        sol[eid] = (np.array(vals, dtype=float), i)
        i += 3
    return i0, sol


def build_f01():
    """Surgical clone: rewrite ONLY h tokens in SOLUTION cards of historical F00 deck."""
    t0 = time.time()
    donor = dict(np.load(DONOR_NPZ, allow_pickle=True))
    hq = donor["hq"]; ht = donor["ht"]
    q_row = {int(e): i for i, e in enumerate(donor["q_eids"])}
    t_row = {int(e): i for i, e in enumerate(donor["t_eids"])}

    with open(DECK_F00, encoding="utf-8", errors="replace") as f:
        raw = f.read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.splitlines()
    i0, sol = parse_solution_block(lines)
    assert len(sol) == 26611, len(sol)

    new_lines = list(lines)
    n_quad_changed_cards = 0
    n_quad_tokens_changed = 0
    n_tri_changed_cards = 0
    max_quad_delta = 0.0
    for eid, (sv, li) in sol.items():
        sv = sv.copy()
        if eid in q_row:  # quad: parent-max replicated to slots 5-8, 9-12, 16 (idx 4-7, 8-11, 15)
            hmax = float(hq[q_row[eid]].max())
            old_tokens = [float(sv[k]) for k in (4, 5, 6, 7, 8, 9, 10, 11, 15)]
            new_sv = sv.copy()
            for k in (4, 5, 6, 7, 8, 9, 10, 11, 15):
                new_sv[k] = hmax
            # token-level change detection at printed precision
            oc = fmt_tokens(eid, list(sv)); nc = fmt_tokens(eid, list(new_sv))
            if oc != nc:
                n_quad_changed_cards += 1
                ot = []
                for c in oc:
                    ot += [t.strip() for t in c.split(",")]
                nt = []
                for c in nc:
                    nt += [t.strip() for t in c.split(",")]
                n_quad_tokens_changed += sum(1 for a, b in zip(ot, nt) if a != b)
                max_quad_delta = max(max_quad_delta, float(np.abs(new_sv[[4, 5, 6, 7, 8, 9, 10, 11, 15]] -
                                                                 sv[[4, 5, 6, 7, 8, 9, 10, 11, 15]]).max()))
            new_lines[li], new_lines[li + 1], new_lines[li + 2] = nc
        else:  # tri: single value ht -> slots 5,6,7,8,9,16 (idx 4,5,6,7,8,15); defect-fix vs hist ht/3
            h1 = float(ht[t_row[eid]])
            new_sv = sv.copy()
            for k in (4, 5, 6, 7, 8, 15):
                new_sv[k] = h1
            oc = fmt_tokens(eid, list(sv)); nc = fmt_tokens(eid, list(new_sv))
            if oc != nc:
                n_tri_changed_cards += 1
            new_lines[li], new_lines[li + 1], new_lines[li + 2] = nc

    # header comment: prepend a provenance line? NO -- keep deck byte-structure identical except tokens.
    # (Changing header would add a diff line; provenance lives in the record JSON instead.)
    with open(OUT_F01_DECK, "w", encoding="utf-8", newline="") as f:
        f.write(nl.join(new_lines) + nl)

    # transferred-fields NPZ (manifest-ready arrays; NOT an executed copy)
    h_B1_q = hq.max(axis=1)
    np.savez_compressed(
        OUT_F01_NPZ,
        recip_d_vals=np.clip(donor["d_nodes"], 0.0, 1.0),  # documented NPZ route; deck davg preserved verbatim (see record)
        recip_u_vals=donor["u"],
        h_B1_quad_per_gp=h_B1_q[:, None] * np.ones((1, 4)),
        h_B0_quad_per_gp=hq,
        h_B1_tri=ht.copy(),
        h_B0_tri_hist_deck=ht / 3.0,
        q_eids=donor["q_eids"], t_eids=donor["t_eids"], all_nids=donor["all_nids"],
    )
    stats = {
        "n_quad_cards_rewritten": n_quad_changed_cards,
        "n_quad_tokens_changed_at_print_precision": n_quad_tokens_changed,
        "n_tri_cards_rewritten": n_tri_changed_cards,
        "max_quad_h_delta": max_quad_delta,
        "seconds": round(time.time() - t0, 1),
    }
    return stats


def build_f10(orch):
    """Assemble F10 on F11 phys with copied recip_d + npz h_B0 verbatim. Also F11 replica byte-check."""
    t0 = time.time()
    fz = np.load(NPZ_F11, allow_pickle=True)
    keys = fz["h_B1_keys"]; b1 = fz["h_B1_vals"]; b0 = fz["h_B0_vals"]
    recip_d = {int(lab): float(v) for lab, v in zip(fz["recip_d_nodes"], fz["recip_d_vals"])}
    recip_h_B0 = {(int(e), int(g)): float(v) for (e, g), v in zip(keys, b0)}
    recip_h_B1 = {(int(e), int(g)): float(v) for (e, g), v in zip(keys, b1)}

    # --- verification: F11 replica must reproduce shipped deck byte-for-byte ---
    orch.assemble_coupled_deck(PHYS_F11, SCRATCH_REPLICA, recip_d, recip_h_B1,
                               donor_u2=DONOR_U2_EXACT, target_u2=TARGET_U2, cycle_idx=22)
    rep_sha = sha256_file(SCRATCH_REPLICA)
    ship_sha = sha256_file(DECK_F11)
    replica_ok = (rep_sha == ship_sha)
    os.remove(SCRATCH_REPLICA)

    # --- F10 ---
    orch.assemble_coupled_deck(PHYS_F11, OUT_F10_DECK, recip_d, recip_h_B0,
                               donor_u2=DONOR_U2_EXACT, target_u2=TARGET_U2, cycle_idx=22)
    # NPZ arrays for F10 (manifest-ready): copied recip_u/d verbatim + B0 (and B1 ref for contrast)
    np.savez_compressed(
        OUT_F10_NPZ,
        recip_d_nodes=fz["recip_d_nodes"], recip_d_vals=fz["recip_d_vals"], recip_u_vals=fz["recip_u_vals"],
        h_B0_keys=keys, h_B0_vals=b0, h_B1_vals_ref=b1,
    )
    stats = {
        "f11_replica_byte_identical": bool(replica_ok),
        "f11_replica_sha": rep_sha, "f11_shipped_sha": ship_sha,
        "seconds": round(time.time() - t0, 1),
    }
    return stats


def semantic_diff(path_a, path_b, label_a, label_b, out_txt, max_show=40):
    """Line/token semantic diff restricted to SOLUTION block + global line comparison."""
    la = open(path_a, encoding="utf-8", errors="replace").read().splitlines()
    lb = open(path_b, encoding="utf-8", errors="replace").read().splitlines()
    ia = next(i for i, l in enumerate(la) if l.startswith("*INITIAL CONDITIONS, TYPE=SOLUTION"))
    ib = next(i for i, l in enumerate(lb) if l.startswith("*INITIAL CONDITIONS, TYPE=SOLUTION"))
    # solution block ends at next * keyword
    def block_end(lines, i0):
        j = i0 + 1
        while j < len(lines) and not lines[j].startswith("*"):
            j += 1
        return j
    ea, eb = block_end(la, ia), block_end(lb, ib)
    head_a, head_b = la[:ia], lb[:ib]
    pre_a, pre_b = la[ia:ea], lb[ib:eb]
    tail_a, tail_b = la[ea:], lb[eb:]
    n_diff_lines = sum(1 for x, y in zip(la, lb) if x != y) + abs(len(la) - len(lb))
    sol_diff_lines = sum(1 for x, y in zip(pre_a, pre_b) if x != y)
    shown = []
    shown.append("SEMANTIC DIFF %s (%s) vs %s (%s)" % (label_a, os.path.basename(path_a), label_b, os.path.basename(path_b)))
    shown.append("lines: A=%d B=%d | differing lines total=%d | SOLUTION-block differing lines=%d" %
                 (len(la), len(lb), n_diff_lines, sol_diff_lines))
    shown.append("HEAD (pre-SOLUTION) identical: %s | TAIL (post-SOLUTION) identical: %s" %
                 (head_a == head_b, tail_a == tail_b))
    shown.append("--- first %d differing SOLUTION lines (A | B) ---" % max_show)
    c = 0
    for x, y in zip(pre_a, pre_b):
        if x != y:
            shown.append("A: %s\nB: %s" % (x, y))
            c += 1
            if c >= max_show:
                break
    with open(out_txt, "w", encoding="utf-8") as f:
        f.write("\n".join(shown) + "\n")
    return {
        "label_a": label_a, "label_b": label_b,
        "lines_a": len(la), "lines_b": len(lb),
        "differing_lines_total": int(n_diff_lines),
        "solution_block_differing_lines": int(sol_diff_lines),
        "solution_block_lines_a": len(pre_a), "solution_block_lines_b": len(pre_b),
        "head_identical": bool(head_a == head_b), "tail_identical": bool(tail_a == tail_b),
        "diff_txt": os.path.relpath(out_txt, ROOT).replace("\\", "/"),
    }


def main():
    t_start = time.time()
    orch = load_orchestrator()
    print("[gen] orchestrator loaded: %s (ABAQUS_AVAILABLE=%s)" % (ORCH_PATH, orch.ABAQUS_AVAILABLE), flush=True)

    inputs = {
        "donor_npz": {"path": os.path.relpath(DONOR_NPZ, ROOT).replace("\\", "/"), "sha256": sha256_file(DONOR_NPZ), "bytes": os.path.getsize(DONOR_NPZ)},
        "audit21": {"path": os.path.relpath(AUDIT21, ROOT).replace("\\", "/"), "sha256": sha256_file(AUDIT21), "bytes": os.path.getsize(AUDIT21)},
        "deck_F00_hist": {"path": os.path.relpath(DECK_F00, ROOT).replace("\\", "/"), "sha256": sha256_file(DECK_F00), "bytes": os.path.getsize(DECK_F00)},
        "deck_F11": {"path": os.path.relpath(DECK_F11, ROOT).replace("\\", "/"), "sha256": sha256_file(DECK_F11), "bytes": os.path.getsize(DECK_F11)},
        "phys_F11": {"path": os.path.relpath(PHYS_F11, ROOT).replace("\\", "/"), "sha256": sha256_file(PHYS_F11), "bytes": os.path.getsize(PHYS_F11)},
        "npz_F11_fields": {"path": os.path.relpath(NPZ_F11, ROOT).replace("\\", "/"), "sha256": sha256_file(NPZ_F11), "bytes": os.path.getsize(NPZ_F11)},
        "orchestrator": {"path": os.path.relpath(ORCH_PATH, ROOT).replace("\\", "/"), "sha256": sha256_file(ORCH_PATH), "bytes": os.path.getsize(ORCH_PATH)},
        "uel_290": {"path": os.path.relpath(UEL_290, ROOT).replace("\\", "/"), "sha256": sha256_file(UEL_290), "bytes": os.path.getsize(UEL_290)},
    }
    print("[gen] building F01 (surgical clone) ...", flush=True)
    f01_stats = build_f01()
    print("[gen] F01:", f01_stats, flush=True)
    print("[gen] building F10 (assembled) + F11 replica check ...", flush=True)
    f10_stats = build_f10(orch)
    print("[gen] F10:", f10_stats, flush=True)

    print("[gen] semantic diffs ...", flush=True)
    diff_f00_f01 = semantic_diff(DECK_F00, OUT_F01_DECK, "F00_historical", "F01_parentmax", OUT_DIFF_F00_F01)
    diff_f11_f10 = semantic_diff(DECK_F11, OUT_F10_DECK, "F11_parentmax", "F10_existingB0", OUT_DIFF_F11_F10)
    print("[gen] F00-vs-F01:", diff_f00_f01, flush=True)
    print("[gen] F11-vs-F10:", diff_f11_f10, flush=True)

    # post-generation SOLUTION parse-back verification (token round-trip)
    def parse_sol(path):
        lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
        _, sol = parse_solution_block(lines)
        return {e: v[0] for e, v in sol.items()}
    donor = dict(np.load(DONOR_NPZ, allow_pickle=True))
    sol01 = parse_sol(OUT_F01_DECK)
    sol00 = parse_sol(DECK_F00)
    q_row = {int(e): i for i, e in enumerate(donor["q_eids"])}
    t_row = {int(e): i for i, e in enumerate(donor["t_eids"])}
    md_q = 0.0; md_t = 0.0; md_d_tokens = 0.0
    for eid, sv in sol01.items():
        if eid in q_row:
            md_q = max(md_q, float(np.abs(sv[[4, 5, 6, 7, 8, 9, 10, 11, 15]] -
                                          float(donor["hq"][q_row[eid]].max())).max()))
        else:
            md_t = max(md_t, abs(float(sv[4]) - float(donor["ht"][t_row[eid]])))
        md_d_tokens = max(md_d_tokens, float(np.abs(sv[[0, 1, 2, 3, 12, 13, 14, 16, 17]] -
                                                    sol00[eid][[0, 1, 2, 3, 12, 13, 14, 16, 17]]).max()))
    sol10 = parse_sol(OUT_F10_DECK)
    sol11 = parse_sol(DECK_F11)
    fz = np.load(NPZ_F11, allow_pickle=True)
    key_to_b0 = {(int(e), int(g)): float(v) for (e, g), v in zip(fz["h_B1_keys"], fz["h_B0_vals"])}
    md10 = 0.0
    for eid, sv in sol10.items():
        gps = (1, 2, 3, 4) if (eid, 2) in key_to_b0 else (1,)
        for gp in gps:
            md10 = max(md10, abs(float(sv[3 + gp]) - key_to_b0[(eid, gp)]))
    md_d10_11 = 0.0
    for eid in sol10:
        md_d10_11 = max(md_d10_11, float(np.abs(sol10[eid][[0, 1, 2, 3, 12, 13, 14, 16, 17]] -
                                                sol11[eid][[0, 1, 2, 3, 12, 13, 14, 16, 17]]).max()))

    record = {
        "record": "F01_F10_PREPARATION_RECORD_AGENT2_FACTORIAL_OFFLINE",
        "operation": "Offline deck generation only. 0 PBS, 0 solves, 0 datachecks, 0 SSH, 0 Abaqus. "
                     "Writes confined to models/pandey_kumar_mode1/326_case3_factorial_p1/ (f01_/f10_ files) "
                     "and results/validation/case3_orchestration/agent2_factorial/. Agent3 final_runtime_v2 "
                     "and prospective_prep untouched (read-only). Generated decks are MANIFEST-READY "
                     "(hashes recorded); executed-copy staging is a later, separately authorized step -- "
                     "NOT performed here. No submission authorized by this file.",
        "objective": "Prepare the two missing 2x2 cells: F01 (A0B1: original C21 mesh + parent-max SOLUTION GP "
                     "values) and F10 (A1B0: F11 mesh cb5da6cb... + existing-operator B0 GP values), each "
                     "single-variable vs its pair (F00 / F11 respectively).",
        "definitions_ref": "FACTORIAL_DEFINITIONS.json (same directory): A0=same-mesh identity transfer; "
                           "A1=changed receiver (F11 mesh sha256 CB5DA6CB...); B0=convex-clamp trial transfer "
                           "(orchestrator transfer_gp_history); B1=parent-max (factorial_offline transfer_gp_B1).",
        "inputs": inputs,
        "F01_A0B1": {
            "construction": "Surgical line/token clone of historical F00 deck " + inputs["deck_F00_hist"]["sha256"] +
                            ": ONLY *INITIAL CONDITIONS, TYPE=SOLUTION* h-tokens rewritten (quad slots 5-8,9-12,16 := "
                            "element max of donor hq replicated; tri slots 5-9,16 := ht single value). All other bytes "
                            "verbatim (nodes/conn/coords, d-tokens incl. historical recip_d davg + deg, steps/BCs/output). "
                            "Rationale for clone-vs-reassemble: historical F00 recip_d is NOT reproducible from the "
                            "authenticated NPZ (davg max dev 0.0561; LSDR-inverse rms dev 0.0074 -- see "
                            "F00_COMPARABILITY_AUDIT.json §recip_d_provenance). Reassembling from NPZ d_nodes would "
                            "change a second factor and invalidate the F01-vs-F00 contrast. The clone preserves the "
                            "historical nodal route EXACTLY.",
            "documented_deviation_tri_defect_fix": "Historical F00 tri h = ht/3 (orchestrator transfer_gp_history tri branch "
                            "averages (eid,1..3) with missing (eid,2),(eid,3) defaulting to 0 -- verified offline: identity "
                            "transfer reproduces ht/3 exactly). F01 writes ht (the single donor tri GP value), i.e. the "
                            "parent-max-correct tri value. This is a change IN the B-factor values on tri cards only "
                            "(611 cards); it is declared here and in the audit. Alternative (preserve ht/3) would bake a "
                            "known operator defect into the B1 cell and confound B1-on-tri with the defect. Quad cards "
                            "(26000) are unaffected by this choice. Tri-split reporting remains mandatory.",
            "mesh": "C21 bitwise (inherited verbatim from F00 deck; audit cycle21==cycle22 econ_conn/ncoords/nlabels equal, "
                    "deck NODE..SOLUTION section byte-identical C21-deck vs C22-deck -- see audit). Standalone PHYS file: "
                    "NOT GENERATED (mesh identity is the embedded F00 deck mesh section; a standalone PHYS extraction "
                    "would be a new artefact -- staging step may extract it from the F00 deck U1/U3 layers if needed).",
            "donor": "C21 Step-2-Advance inc7 frame i=2 (fv 0.043562501668930054, u2 0.27179256081581116, RF2 0.4573776125907898), "
                     "NPZ B48854FA... TRIAL-PROXY labelled (SDV2 terminal frame; never committed export).",
            "uel_required": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6 (not staged by this offline prep; "
                            "executed-copy staging must pin this hash).",
            "controls": "Inherited verbatim from F00 deck: Step-1-Hold *STATIC INC=100 N_RP DOF2=0.2718 (CONST_HOLD); "
                        "Step-2-Advance *STATIC,RIKS 0.002,1.0,1e-14,0.05,1.0 OP=MOD N_RP DOF2=0.2818.",
            "generation_stats": f01_stats,
            "deck": {"path": os.path.relpath(OUT_F01_DECK, ROOT).replace("\\", "/"),
                     "sha256": sha256_file(OUT_F01_DECK), "bytes": os.path.getsize(OUT_F01_DECK)},
            "fields_npz": {"path": os.path.relpath(OUT_F01_NPZ, ROOT).replace("\\", "/"),
                           "sha256": sha256_file(OUT_F01_NPZ), "bytes": os.path.getsize(OUT_F01_NPZ),
                           "note": "Manifest-ready arrays (hq parent-max, hq B0, ht, ht/3 hist). recip_d_vals in this NPZ is the "
                                   "NPZ d_nodes (documented route) and is NOT the deck's historical recip_d; the DECK is "
                                   "authoritative for the cell. Staging must copy the deck, not rebuild from this NPZ."},
            "parseback_verification": {
                "quad_h_vs_parentmax_maxabs": md_q,
                "tri_h_vs_ht_maxabs": md_t,
                "non_h_tokens_vs_F00_maxabs": md_d_tokens,
                "note": "Parse-back tolerance is deck print precision (%14.7e, ~1e-7 relative); maxabs over H~1373 values is "
                        "expected ~5e-05. non_h_tokens must be 0.0 (verbatim clone).",
            },
        },
        "F10_A1B0": {
            "construction": "Orchestrator assemble_coupled_deck (models/.../290_method_c_case3 copy, sha256 in inputs; transfer/"
                            "assemble functions byte-identical to scripts/remeshing copy 9DDE7BB8...) on receiver_phys_inp = F11 "
                            "phys (CB5DA6CB...), recip_d = F11 recip_d verbatim (NPZ 7454BC0F...), recip_u recorded verbatim in "
                            "fields NPZ below, recip_h_gp = h_B0_vals verbatim from the same NPZ (the recorded orchestrator "
                            "convex-clamp B0 output at F11 make). donor_u2=0.27179256081581116 (deck %.4f -> 0.2718), "
                            "target_u2=0.2818, cycle_idx=22. Independent offline reproduction of the NPZ B0 array via "
                            "orchestrator transfer_gp_history agrees to max 2.5e-04 (3/86866 GPs: (20417,3),(19511,3),(20524,1) "
                            "differ by 1.0e-04..2.5e-04 -- locator tie-break/Newton-path sensitivity at near-tie hosts; logged "
                            "in audit). The NPZ array is used verbatim so F10-vs-F11 is bit-exact single-variable in GP values.",
            "mesh_single_variable_proof": "Same phys file path + sha256 CB5DA6CB... as F11; assembled deck HEAD (pre-SOLUTION) "
                                         "byte-identical to shipped F11 deck (semantic diff HEAD identical=true). Receiver "
                                         "connectivity/coords/donor/nodal transfer EXACTLY as F11; only GP history operator "
                                         "differs (B0 vs B1 values).",
            "donor": "Same fixed donor identity as F01/F11 (C21 inc7 i=2, NPZ B48854FA..., TRIAL-PROXY).",
            "uel_required": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6 (staging pin; not staged here).",
            "controls": "Step-1-Hold *STATIC INC=100 N_RP DOF2=0.2718; Step-2-Advance *STATIC,RIKS 0.002,1.0,1e-14,0.05,1.0 "
                        "OP=MOD N_RP DOF2=0.2818 -- byte-identical step blocks to F11 deck (assembler-generated; verified by "
                        "semantic-diff TAIL identical=true, which includes the step blocks).",
            "generation_stats": f10_stats,
            "deck": {"path": os.path.relpath(OUT_F10_DECK, ROOT).replace("\\", "/"),
                     "sha256": sha256_file(OUT_F10_DECK), "bytes": os.path.getsize(OUT_F10_DECK)},
            "fields_npz": {"path": os.path.relpath(OUT_F10_NPZ, ROOT).replace("\\", "/"),
                           "sha256": sha256_file(OUT_F10_NPZ), "bytes": os.path.getsize(OUT_F10_NPZ),
                           "note": "Manifest-ready: recip_d/u copied verbatim from F11 NPZ; h_B0_vals copied verbatim; "
                                   "h_B1_vals_ref retained for contrast audit. Executed-copy staging must copy the assembled "
                                   "deck (hash above), not rebuild."},
            "parseback_verification": {
                "h_vs_npz_B0_maxabs": md10,
                "non_h_tokens_vs_F11_maxabs": md_d10_11,
                "note": "Tolerance is deck print precision. non_h_tokens must be 0.0.",
            },
        },
        "semantic_diffs": {"F00_vs_F01": diff_f00_f01, "F11_vs_F10": diff_f11_f10},
        "single_variable_proofs": {
            "F01_vs_F00": "HEAD identical AND TAIL identical AND non-h SOLUTION tokens identical (parse-back 0.0); ONLY h tokens "
                          "differ (quad parent-max replication + tri defect-fix ht). d-avg/deg tokens verbatim.",
            "F10_vs_F11": "HEAD identical AND TAIL identical AND non-h SOLUTION tokens identical (parse-back 0.0); ONLY h tokens "
                          "differ (B0 vs B1 values). Mesh phys hash identical (CB5DA6CB...).",
        },
        "staging_readiness": {
            "status": "MANIFEST-READY (hashes recorded above). Executed-copy staging (copy deck+UEL CE8D into a run dir, fresh "
                      "datacheck, then solve) NOT performed here; each cell needs its own Decision-A envelope (1 DC + 1 solve). "
                      "F11 solve remains Agent3-owned (deck 13750172... DC PASS 1428701; solve NOT run). This prep does not "
                      "touch Agent3 final_runtime_v2 outputs.",
            "pbs_consumed_by_this_prep": 0,
        },
        "runtime_s_total": round(time.time() - t_start, 1),
    }
    with open(OUT_RECORD, "w", encoding="utf-8") as f:
        json.dump(record, f, indent=1)
    print("[gen] record ->", OUT_RECORD, flush=True)
    print("[gen] F01 deck sha:", record["F01_A0B1"]["deck"]["sha256"], flush=True)
    print("[gen] F10 deck sha:", record["F10_A1B0"]["deck"]["sha256"], flush=True)
    print("[gen] DONE in %.1fs" % (time.time() - t_start), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
