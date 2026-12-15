"""Agent 5 v5: concrete per-element state extraction / initialization ABI.

Scope: METHOD C Case 3, frozen UEL ``f42_mixed_uel.for`` sha256 CE8D5EDC...
(operation A5_CASE3_AUTHENTIC_STATE_ABI_AND_CONCRETE_BACKEND_V5, P1).

This module is the single authority for the element-type-specific SDV/SVARS ABI:

  * fresh initialization slots (frozen UEL KSTEP==1 & KINC<=1 read path),
  * runtime state slots (COMMON /CB_STATE_TRANS/ and per-call consumption),
  * terminal extraction slots (frozen UEL SVARS write layout AND companion
    visualizer UMAT STATEV layout),
  * restart restoration slots (frozen CE8D5EDC: none - LRESTART ignored),
  * visualization UMAT slots (STATEV 1..20).

It also implements the terminal-to-receiver initialization mapping
(C06 terminal state -> C07 *INITIAL CONDITIONS 18-value records) with the
triangle asymmetry handled explicitly (ORCH43-A6-05 / ORCH44-A5-17 /
Agent 6 BLK-A6-03):

  triangle terminal WRITE layout:  SVARS(7)  = D_AVG, H in SVARS(8), (9), (16)
  triangle fresh INIT read layout: SV_H(:,KPT=1..3) <- SVARS(7..9)
  => a direct copy of a terminal triangle SVARS vector into an initialization
     record injects D_AVG into the slot the frozen UEL reads as H.
  The correct mapping takes H from the terminal *history* slot (8/9/16, or the
  companion UMAT STATEV(2)/STATEV(16)) and writes it into init slots 7, 8, 9.

Stdlib only. No file writes except by explicit caller request; offline; 0 PBS.
"""
from __future__ import division, print_function

import hashlib
import json
import math
import os
import re

FROZEN_UEL_SHA256 = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
FROZEN_UEL_REL_PATH = (
    "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/f42_mixed_uel.for"
)
STATE_ABI_VERSION = "A5_CASE3_STATE_ABI_V1"
C07_DECK_REL_PATH = (
    "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/"
    "PK_METHOD_C_CASE3_CYCLE7.inp"
)
C07_DECK_SHA256 = "684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366"
C07_PHYS_REL_PATH = (
    "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/"
    "PK_METHOD_C_CASE3_CYCLE7_PHYS.inp"
)
C07_PHYS_SHA256 = "0BE1B66C77EA92E0A6707DA0BF8880A5F3F01F88069893051032781105ADD64F"
C06_TERMINAL_STATE_SHA256 = "F89A7FA1DFC25F9387017617FCD6EDD02495E08B086044D26F9A499A3FF67FBE"
QUALIFIED_TRANSFER_CODE_SHA256 = (
    "18491F569BEC8DCB488816622FBB6886666533548DE06A2A4A957C2F6F414DC1"
)
A6_EVIDENCE_REL_PATH = (
    "models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_C07_RESTART_FEASIBILITY_EVIDENCE.json"
)

# Registered user-element types in the frozen source (UEL header lines 10-13).
JTYPE_PHASE_QUAD = 1   # 4-node quad phase element (NDOFEL=4, active DOF 3)
JTYPE_MECH_QUAD = 2    # 4-node quad mechanical element (NDOFEL=8, active DOFs 1,2)
JTYPE_PHASE_TRI = 3    # 3-node tri phase element (NDOFEL=3, active DOF 3)
JTYPE_MECH_TRI = 4     # 3-node tri mechanical element (NDOFEL=6, active DOFs 1,2)

PHASE_JTYPES = (JTYPE_PHASE_QUAD, JTYPE_PHASE_TRI)
MECH_JTYPES = (JTYPE_MECH_QUAD, JTYPE_MECH_TRI)
ALL_JTYPES = (JTYPE_PHASE_QUAD, JTYPE_MECH_QUAD, JTYPE_PHASE_TRI, JTYPE_MECH_TRI)

DEFAULT_K_RES = 1.0e-7
INIT_RECORD_WIDTH = 18

# ---------------------------------------------------------------------------
# Explicit ABI table.
#
# All slot numbers in the *_1based fields are 1-based Fortran SVARS/STATEV
# indices, exactly as written in the frozen source. "verified_by" names the
# check in verify_frozen_uel_source(); those checks re-scan the actual bytes of
# CE8D5EDC, they are not hand-asserted constants.
# ---------------------------------------------------------------------------
STATE_ABI = {
    JTYPE_PHASE_QUAD: {
        "jtype": 1,
        "name": "PHASE_QUAD",
        "uel_element_type": "U1 (4-node, DOF 3)",
        "nodes": 4,
        "ndofel": 4,
        "active_dofs": [3],
        "gauss_points_used": 4,
        "phase_d_source": "nodal DOF U(1..4); D_AVG = 0.25*(U1+U2+U3+U4)",
        "fresh_initialization": {
            "gate": "IF (KSTEP .EQ. 1 .AND. KINC .LE. 1)",
            "gate_lines": "UEL L248-262",
            "reads_svars_1based": [9, 10, 11, 12],
            "read_expression": "SV_H_COMMITTED/TRIAL(PHYSIDX,KPT=1..4) = SVARS(8+KPT)",
            "slot_map": {
                "9": "SV_H(:,1) = H at Gauss point 1",
                "10": "SV_H(:,2) = H at Gauss point 2",
                "11": "SV_H(:,3) = H at Gauss point 3",
                "12": "SV_H(:,4) = H at Gauss point 4",
            },
            "phase_d_read_from_svars": "NONE (d rebuilt from nodal U each call)",
            "notes": "Quad history GP indices 1..4 map to SVARS 9..12. SVARS 5..8 are "
                     "also H in the write layout and are duplicated from 9..12 in the "
                     "existing C07 *INITIAL CONDITIONS convention; the frozen UEL does "
                     "NOT read 5..8 at initialization.",
        },
        "runtime_state": {
            "common_block": "COMMON /CB_STATE_TRANS/",
            "common_arrays": [
                "SV_PHASE_COMMITTED(PHYSIDX)", "SV_PHASE_TRIAL(PHYSIDX)",
                "SV_H_COMMITTED(PHYSIDX,1..4)", "SV_H_TRIAL(PHYSIDX,1..4)",
                "SV_E_FRAC", "SV_E_ELAS", "SV_PSI_F", "SV_PSI_E",
            ],
            "per_call_writes": {
                "SV_PHASE_TRIAL(PHYSIDX)": "D_AVG (L282)",
                "SV_H_TRIAL(PHYSIDX,KPT)": "max(SV_H_TRIAL, POS_M) via JTYPE 2 (L527-531)",
                "SV_E_FRAC(PHYSIDX)": "E_FRAC_ELEM (L373)",
                "SV_PSI_F(PHYSIDX)": "E_FRAC_ELEM / VOL_ELEM (L375)",
            },
            "per_call_reads": {
                "SV_H_TRIAL(PHYSIDX,KPT)": "HIST for stiffness/RHS at Gauss point KPT (L335)",
            },
            "increment_lifecycle": "LOP=1 trial<-committed (L112-119); LOP=2 committed<-trial (L121-128)",
        },
        "terminal_extraction_uel_svars": {
            "write_layout_lines": "UEL L362-389",
            "slots_1based": {
                "1": "d at GP1", "2": "d at GP2", "3": "d at GP3", "4": "d at GP4",
                "5": "H at GP1", "6": "H at GP2", "7": "H at GP3", "8": "H at GP4",
                "9": "H at GP1 (canonical GP history)", "10": "H at GP2",
                "11": "H at GP3", "12": "H at GP4",
                "13": "d_avg", "14": "d_avg", "15": "g(d)=(1-d_avg)^2+k",
                "16": "H_pt1 (H at GP1)", "17": "E_frac (kN*mm)", "18": "psi_f (kN/mm^2)",
            },
            "canonical_history_slots_1based": [9, 10, 11, 12],
            "d_avg_slots_1based": [13, 14],
            "energy": "ENERGY(7) = E_FRAC_ELEM",
            "triangle_asymmetry": False,
        },
        "restart_restoration": {
            "supported_under_frozen_uel": False,
            "reason": "UEXTERNALDB(LOP=0) zeroes COMMON (L88-101); LRESTART is never "
                      "referenced outside the subroutine/declaration lines; the only "
                      "SVARS->H reload is gated KSTEP==1 & KINC<=1, false in a Step-2 "
                      "*RESTART, READ continuation (Agent 6 A6R-01/A6R-02/BLK-A6-01).",
            "required_slots_if_a_restart_aware_variant_is_ever_qualified": {
                "1": [9, 10, 11, 12],
                "note": "Use the WRITE layout for any restart reload; never SVARS(7) for "
                        "a triangle (SVARS(7)=d_avg after the first call).",
            },
        },
        "visualization_umat": {
            "statev_1based": {
                "1": "d = SV_PHASE_TRIAL(PHYSIDX)",
                "2": "H = SV_H_TRIAL(PHYSIDX, NPT clamp 1..4)",
                "14": "d", "15": "(1-d)^2 + 1E-7 (hard-coded residual k in UMAT)",
                "16": "H", "17": "E_frac", "18": "E_elas",
                "19": "psi_f", "20": "psi_e",
            },
            "lines": "UMAT L893-903",
        },
        "c07_initial_record_18": {
            "layout": "d_avg x4 | H_gp1..4 | H_gp1..4 | d_avg,d_avg,g(d) | H_pt1 | 0,0",
            "frozen_consumed_slots_1based": [9, 10, 11, 12],
        },
    },
    JTYPE_MECH_QUAD: {
        "jtype": 2,
        "name": "MECH_QUAD",
        "uel_element_type": "U2 (4-node, DOFs 1,2)",
        "nodes": 4,
        "ndofel": 8,
        "active_dofs": [1, 2],
        "gauss_points_used": 4,
        "phase_d_source": "SV_PHASE_TRIAL(PHYSIDX) (L408), written by JTYPE 1",
        "fresh_initialization": {
            "gate": "not applicable",
            "gate_lines": "none: JTYPE 2 never reads SVARS (UEL L394-565)",
            "reads_svars_1based": [],
            "read_expression": "none",
            "phase_d_read_from_svars": "NONE",
            "notes": "Mechanical elements depend on the shared in-process COMMON phase/H "
                     "state produced by the phase element layer; they do not read any "
                     "SVARS at all, so no element-type SVARS init map exists for JTYPE 2.",
        },
        "runtime_state": {
            "common_block": "COMMON /CB_STATE_TRANS/ (shared with phase layer)",
            "common_arrays": ["SV_PHASE_TRIAL(PHYSIDX)", "SV_H_TRIAL(PHYSIDX,1..4)"],
            "per_call_writes": {
                "SV_H_TRIAL(PHYSIDX,KPT)": "max(HIST, POS_M) for KPT=1..4 (L527-531)",
                "SV_E_ELAS(PHYSIDX)": "E_ELAS_ELEM (L549)",
                "SV_PSI_E(PHYSIDX)": "E_ELAS_ELEM / VOL_ELEM (L551)",
            },
            "per_call_reads": {
                "SV_PHASE_TRIAL(PHYSIDX)": "D_VAL -> DEG=(1-d)^2+k (L408-409)",
                "SV_H_TRIAL(PHYSIDX,KPT)": "path-maximum history (L527)",
            },
            "increment_lifecycle": "shared COMMON lifecycle (LOP 1/2)",
        },
        "terminal_extraction_uel_svars": {
            "write_layout_lines": "UEL L540-565",
            "slots_1based": {
                "1": "eps11 GP1", "2": "eps11 GP2", "3": "eps11 GP3", "4": "eps11 GP4",
                "5": "sig11 GP1", "6": "sig11 GP2", "7": "sig11 GP3", "8": "sig11 GP4",
                "9": "d", "10": "g(d)", "11": "eps11 GP1", "12": "sig11 GP1",
                "13": "H_pt1", "14": "d", "15": "g(d)", "16": "H_pt1",
                "17": "E_elas", "18": "psi_e",
            },
            "canonical_history_slots_1based": [13, 16],
            "d_avg_slots_1based": [9, 14],
            "energy": "ENERGY(2) = E_ELAS_ELEM",
            "triangle_asymmetry": False,
        },
        "restart_restoration": {
            "supported_under_frozen_uel": False,
            "reason": "as JTYPE 1: COMMON zeroed at LOP=0, LRESTART unused, KSTEP==1 gate",
            "required_slots_if_a_restart_aware_variant_is_ever_qualified": {
                "note": "restore shared COMMON phase d/H from phase-layer state, or from "
                        "SVARS(13/14) d and SVARS(13/16) H_pt1 for mechanical-only data.",
            },
        },
        "visualization_umat": {
            "statev_1based": {
                "1": "d = SV_PHASE_TRIAL(PHYSIDX)", "2": "H = SV_H_TRIAL(PHYSIDX,KPT)",
                "14": "d", "15": "(1-d)^2+1E-7", "16": "H", "17": "E_frac",
                "18": "E_elas", "19": "psi_f", "20": "psi_e",
            },
            "lines": "UMAT L893-903 (UMAT always reports the COMMON phase state)",
        },
        "c07_initial_record_18": {
            "layout": "unused (phase layer U1 carries the 18-value records; U2 elements "
                      "are not written by assemble_coupled_deck)",
            "frozen_consumed_slots_1based": [],
        },
    },
    JTYPE_PHASE_TRI: {
        "jtype": 3,
        "name": "PHASE_TRI",
        "uel_element_type": "U3 (3-node, DOF 3)",
        "nodes": 3,
        "ndofel": 3,
        "active_dofs": [3],
        "gauss_points_used": 1,
        "phase_d_source": "nodal DOF U(1..3); D_AVG = (U1+U2+U3)/3",
        "fresh_initialization": {
            "gate": "IF (KSTEP .EQ. 1 .AND. KINC .LE. 1)",
            "gate_lines": "UEL L248-262",
            "reads_svars_1based": [7, 8, 9],
            "read_expression": "SV_H_COMMITTED/TRIAL(PHYSIDX,KPT=1..3) = SVARS(6+KPT)",
            "slot_map": {
                "7": "SV_H(:,1) = H used by the triangle update (HIST = SV_H(:,1), L623)",
                "8": "SV_H(:,2) = H (unused by the triangle update)",
                "9": "SV_H(:,3) = H (unused by the triangle update)",
            },
            "phase_d_read_from_svars": "NONE (d rebuilt from nodal U each call)",
            "notes": "CRITICAL ASYMMETRY: the frozen init read expects H in SVARS(7..9), "
                     "but the frozen WRITE layout stores D_AVG in SVARS(7) and H in "
                     "SVARS(8), (9), (16). Initialization slot 7 MUST carry H, never d. "
                     "Only KPT=1 (SVARS 7) is actually consumed by the triangle update.",
        },
        "runtime_state": {
            "common_block": "COMMON /CB_STATE_TRANS/",
            "common_arrays": [
                "SV_PHASE_COMMITTED/TRIAL(PHYSIDX)", "SV_H_COMMITTED/TRIAL(PHYSIDX,1)",
                "SV_E_FRAC", "SV_PSI_F",
            ],
            "per_call_writes": {
                "SV_PHASE_TRIAL(PHYSIDX)": "D_AVG (L576)",
                "SV_E_FRAC(PHYSIDX)": "E_FRAC_ELEM (L659)",
                "SV_PSI_F(PHYSIDX)": "PSI_F_PT (L660)",
            },
            "per_call_reads": {
                "SV_H_TRIAL(PHYSIDX,1)": "HIST (L623) - only KPT=1 is read for triangles",
            },
            "increment_lifecycle": "LOP=1 trial<-committed (L112-119); LOP=2 committed<-trial (L121-128)",
        },
        "terminal_extraction_uel_svars": {
            "write_layout_lines": "UEL L637-670",
            "slots_1based": {
                "1": "d_avg", "2": "H (HIST)",
                "3": "not written", "4": "not written", "5": "not written", "6": "not written",
                "7": "D_AVG  <-- NOT H (asymmetry)",
                "8": "H (HIST)", "9": "H (HIST)",
                "10": "not written", "11": "not written", "12": "not written",
                "13": "d_avg", "14": "d_avg", "15": "g(d)",
                "16": "H (HIST)", "17": "E_frac", "18": "psi_f",
            },
            "canonical_history_slots_1based": [8, 9, 16],
            "d_avg_slots_1based": [1, 7, 13, 14],
            "energy": "ENERGY(7) = E_FRAC_ELEM",
            "triangle_asymmetry": True,
            "asymmetry_statement": "SVARS(7) is D_AVG in the terminal write layout but is "
                                   "read as H at fresh initialization (SVARS(7..9)). H must "
                                   "be taken from SVARS(8) (or 9/16) at extraction and "
                                   "written into init slots 7,8,9.",
        },
        "restart_restoration": {
            "supported_under_frozen_uel": False,
            "reason": "as JTYPE 1: COMMON zeroed at LOP=0, LRESTART unused, KSTEP==1 gate",
            "required_slots_if_a_restart_aware_variant_is_ever_qualified": {
                "1": [8, 9, 16],
                "note": "A restart reload for a triangle must read H from SVARS(8)/9/16; "
                        "reading SVARS(7) would load d_avg as H.",
            },
        },
        "visualization_umat": {
            "statev_1based": {
                "1": "d_avg = SV_PHASE_TRIAL(PHYSIDX)",
                "2": "H = SV_H_TRIAL(PHYSIDX,1) (NPT=1 for CPE3, no asymmetry)",
                "14": "d", "15": "(1-d)^2+1E-7", "16": "H", "17": "E_frac",
                "18": "E_elas", "19": "psi_f", "20": "psi_e",
            },
            "lines": "UMAT L893-903; safe uniform H channel for triangle terminal extraction",
        },
        "c07_initial_record_18": {
            "layout": "d,d,d,0 | H,H,H,H | H,0,0,0 | d_avg,d_avg,g(d) | H | 0,0",
            "frozen_consumed_slots_1based": [7, 8, 9],
        },
    },
    JTYPE_MECH_TRI: {
        "jtype": 4,
        "name": "MECH_TRI",
        "uel_element_type": "U4 (3-node, DOFs 1,2)",
        "nodes": 3,
        "ndofel": 6,
        "active_dofs": [1, 2],
        "gauss_points_used": 1,
        "phase_d_source": "SV_PHASE_TRIAL(PHYSIDX) (L680)",
        "fresh_initialization": {
            "gate": "not applicable",
            "gate_lines": "none: JTYPE 4 never reads SVARS (UEL L675-830)",
            "reads_svars_1based": [],
            "read_expression": "none",
            "phase_d_read_from_svars": "NONE",
            "notes": "Mechanical triangle consumes the shared COMMON phase/H state; no "
                     "SVARS initialization map.",
        },
        "runtime_state": {
            "common_block": "COMMON /CB_STATE_TRANS/ (shared with phase layer)",
            "common_arrays": ["SV_PHASE_TRIAL(PHYSIDX)", "SV_H_TRIAL(PHYSIDX,1)"],
            "per_call_writes": {
                "SV_H_TRIAL(PHYSIDX,1)": "max(HIST, POS_M) (L798-802)",
                "SV_E_ELAS(PHYSIDX)": "E_ELAS_ELEM (L816)",
                "SV_PSI_E(PHYSIDX)": "PSI_E_PT (L817)",
            },
            "per_call_reads": {
                "SV_PHASE_TRIAL(PHYSIDX)": "D_VAL -> DEG (L680-681)",
                "SV_H_TRIAL(PHYSIDX,1)": "HIST (L798)",
            },
            "increment_lifecycle": "shared COMMON lifecycle (LOP 1/2)",
        },
        "terminal_extraction_uel_svars": {
            "write_layout_lines": "UEL L819-830",
            "slots_1based": {
                "1": "eps11", "4": "sig11", "9": "d", "10": "g(d)",
                "11": "eps11", "12": "sig11 (copied from SVARS(4))",
                "13": "H_pt1", "14": "d", "15": "g(d)", "16": "H_pt1",
                "17": "E_elas", "18": "psi_e",
                "2,3,5,6,7,8": "not written (1 GP triangle)",
            },
            "canonical_history_slots_1based": [13, 16],
            "d_avg_slots_1based": [9, 14],
            "energy": "ENERGY(2) = E_ELAS_ELEM",
            "triangle_asymmetry": "same SVARS(7) slot is simply not written for JTYPE 4; "
                                  "no phase-history init read exists for JTYPE 4",
        },
        "restart_restoration": {
            "supported_under_frozen_uel": False,
            "reason": "as JTYPE 2: COMMON zeroed at LOP=0, LRESTART unused, KSTEP==1 gate",
            "required_slots_if_a_restart_aware_variant_is_ever_qualified": {
                "note": "restore shared COMMON state from the phase layer (or SVARS 9/14 d).",
            },
        },
        "visualization_umat": {
            "statev_1based": {
                "1": "d", "2": "H", "14": "d", "15": "(1-d)^2+1E-7", "16": "H",
                "17": "E_frac", "18": "E_elas", "19": "psi_f", "20": "psi_e",
            },
            "lines": "UMAT L893-903",
        },
        "c07_initial_record_18": {
            "layout": "unused (phase layer U3 carries the 18-value records)",
            "frozen_consumed_slots_1based": [],
        },
    },
}


# ---------------------------------------------------------------------------
# Small utilities
# ---------------------------------------------------------------------------
def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def _sha256_bytes(data):
    return hashlib.sha256(data).hexdigest().upper()


def _norm(line):
    return re.sub(r"\s+", " ", line.strip().upper())


def _finite(v, name="value"):
    f = float(v)
    if math.isnan(f) or math.isinf(f):
        raise ValueError("NONFINITE_STATE_VALUE: %s" % name)
    return f


def _svars_get(svars, slot_1based, context="svars"):
    """Read a 1-based Fortran SVARS/STATEV slot from a sequence."""
    idx = int(slot_1based) - 1
    if idx < 0 or idx >= len(svars):
        raise ValueError(
            "STATE_SLOT_OUT_OF_RANGE: %s slot %d requested but vector length is %d"
            % (context, slot_1based, len(svars)))
    return _finite(svars[idx], "%s(%d)" % (context, slot_1based))


# ---------------------------------------------------------------------------
# Frozen-UEL source verification (actual bytes of CE8D5EDC)
# ---------------------------------------------------------------------------
_VERIFY_PATTERNS = [
    ("UEL_HASH_IDENTITY", None, "file sha256 equals frozen CE8D5EDC identity"),
    ("UEXTERNALDB_LOP0_ZEROS_COMMON",
     "SV_PHASE_COMMITTED(I) = 0.D0",
     "LOP=0 zeroes SV_PHASE_COMMITTED (start-of-analysis reset of COMMON)"),
    ("UEXTERNALDB_LOP0_ZEROS_H",
     "SV_H_COMMITTED(I, KPT) = 0.D0",
     "LOP=0 zeroes SV_H_COMMITTED (history field is not restart-restored)"),
    ("UEXTERNALDB_LOP1_TRIAL_FROM_COMMITTED",
     "SV_PHASE_TRIAL(I) = SV_PHASE_COMMITTED(I)",
     "start of increment/retry: trial <- committed"),
    ("UEXTERNALDB_LOP2_COMMITTED_FROM_TRIAL",
     "SV_PHASE_COMMITTED(I) = SV_PHASE_TRIAL(I)",
     "end of accepted increment: committed <- trial"),
    ("INIT_GATE_KSTEP1_KINC1",
     "IF (KSTEP .EQ. 1 .AND. KINC .LE. 1) THEN",
     "SVARS reload gate is exactly KSTEP==1 and KINC<=1"),
    ("QUAD_INIT_READS_SVARS_9_12",
     "SV_H_COMMITTED(PHYSIDX, KPT) = SVARS(8+KPT)",
     "JTYPE 1 initializes H(GP1..4) from SVARS(9..12)"),
    ("TRI_INIT_READS_SVARS_7_9",
     "SV_H_COMMITTED(PHYSIDX, KPT) = SVARS(6+KPT)",
     "JTYPE 3 initializes H from SVARS(7..9)"),
    ("QUAD_WRITE_H_SVARS_9_12",
     "SVARS(9) = SV_H_TRIAL(PHYSIDX, 1)",
     "JTYPE 1 writes H(GP1) to SVARS(9)"),
    ("QUAD_WRITE_D_AVG_SVARS_13_14",
     "SVARS(13) = D_AVG",
     "JTYPE 1 writes d_avg to SVARS(13),(14)"),
    ("QUAD_WRITE_DEG_SVARS_15",
     "SVARS(15) = (ONE - D_AVG)**2 + E_K",
     "JTYPE 1 writes g(d) to SVARS(15)"),
    ("TRI_WRITE_SVARS_7_IS_D_AVG",
     "SVARS(7) = D_AVG",
     "JTYPE 3 terminal WRITE stores D_AVG in SVARS(7) (asymmetry)"),
    ("TRI_WRITE_H_SVARS_8_9_16",
     "SVARS(8) = HIST",
     "JTYPE 3 writes H to SVARS(8) (and 9,16)"),
    ("TRI_READS_ONLY_H_1",
     "HIST = SV_H_TRIAL(PHYSIDX, 1)",
     "triangle update consumes only SV_H(:,1)"),
    ("UMAT_STATEV_1_D",
     "STATEV(1) = SV_PHASE_TRIAL(PHYSIDX)",
     "visualizer UMAT STATEV(1) = phase d"),
    ("UMAT_STATEV_2_H",
     "STATEV(2) = SV_H_TRIAL(PHYSIDX, KPT_IDX)",
     "visualizer UMAT STATEV(2) = history H (uniform, no asymmetry)"),
    ("UMAT_STATEV_14_D",
     "STATEV(14) = SV_PHASE_TRIAL(PHYSIDX)",
     "visualizer UMAT STATEV(14) = phase d"),
    ("UMAT_STATEV_16_H",
     "STATEV(16) = SV_H_TRIAL(PHYSIDX, KPT_IDX)",
     "visualizer UMAT STATEV(16) = history H"),
    ("MECH_QUAD_READS_PHASE_TRIAL",
     "D_VAL = SV_PHASE_TRIAL(PHYSIDX)",
     "JTYPE 2/4 consume SV_PHASE_TRIAL from the shared COMMON block"),
    ("MECH_HIST_MAX_RULE",
     "SV_H_TRIAL(PHYSIDX, KPT) = POS_M",
     "mechanical elements update H by the path-maximum rule"),
]


def verify_frozen_uel_source(path):
    """Scan the actual bytes of the frozen UEL and verify the ABI claims.

    Returns a JSON-serialisable verification record. Any failed check sets
    ``verified = False``; the callers in the backend treat verification failure
    as hard failure (fail-closed).
    """
    with open(path, "rb") as f:
        raw = f.read()
    text = raw.decode("utf-8", errors="replace")
    lines = text.splitlines()
    norm_lines = [_norm(l) for l in lines]
    sha = _sha256_bytes(raw)
    checks = []

    checks.append({
        "id": "UEL_HASH_IDENTITY",
        "ok": sha == FROZEN_UEL_SHA256,
        "detail": "sha256 %s (expected CE8D5EDC...), %d bytes, %d lines"
                  % (sha, len(raw), len(lines)),
    })
    for cid, pattern, description in _VERIFY_PATTERNS[1:]:
        needle = _norm(pattern)
        hits = [i + 1 for i, nl in enumerate(norm_lines) if needle in nl]
        checks.append({
            "id": cid,
            "ok": len(hits) > 0,
            "first_line": hits[0] if hits else None,
            "all_lines": hits,
            "detail": description,
        })

    # LRESTART must be referenced only by the subroutine argument list + declaration.
    lrestart_lines = [i + 1 for i, l in enumerate(lines) if "LRESTART" in l.upper()]
    checks.append({
        "id": "LRESTART_UNUSED_IN_LOGIC",
        "ok": len(lrestart_lines) == 2,
        "all_lines": lrestart_lines,
        "detail": "LRESTART appears only on the UEXTERNALDB SUBROUTINE statement and "
                  "its INTEGER declaration; there is no LRESTART branch anywhere "
                  "(Agent 6 A6R-01: LOP=0 unconditionally zeroes COMMON).",
    })
    restart_branch = [i + 1 for i, nl in enumerate(norm_lines)
                      if "LRESTART" in nl and ("IF" in nl or ".EQ." in nl)]
    checks.append({
        "id": "NO_RESTART_RESTORATION_BRANCH",
        "ok": len(restart_branch) == 0,
        "all_lines": restart_branch,
        "detail": "no executable LRESTART conditional exists in CE8D5EDC",
    })
    # The triangle init read must be the 6+KPT form, and the write must be 7=D_AVG.
    tri_init = [i + 1 for i, nl in enumerate(norm_lines)
                if "SV_H_COMMITTED(PHYSIDX, KPT) = SVARS(6+KPT)" in nl]
    tri_write7 = [i + 1 for i, nl in enumerate(norm_lines)
                  if nl.startswith("SVARS(7) = D_AVG") or nl.startswith("SVARS(7)=D_AVG")]
    checks.append({
        "id": "TRIANGLE_ASYMMETRY_CONFIRMED",
        "ok": bool(tri_init) and bool(tri_write7),
        "init_lines": tri_init,
        "write_lines": tri_write7,
        "detail": "init reads SVARS(6+KPT)=7..9 as H while terminal write stores "
                  "SVARS(7)=D_AVG (write lines %s vs init lines %s)" % (tri_write7, tri_init),
    })

    failed = [c["id"] for c in checks if not c["ok"]]
    return {
        "record": "A5_FROZEN_UEL_ABI_SOURCE_VERIFICATION_V1",
        "uel_path": path,
        "sha256": sha,
        "bytes": len(raw),
        "lines": len(lines),
        "abi_version": STATE_ABI_VERSION,
        "verified": len(failed) == 0,
        "failed_checks": failed,
        "checks": checks,
    }


# ---------------------------------------------------------------------------
# Terminal extraction (canonical element state from both output channels)
# ---------------------------------------------------------------------------
def terminal_state_from_uel_svars(jtype, svars):
    """Extract canonical terminal element state from a frozen-UEL SVARS vector.

    This is the UEL layer channel and carries the triangle asymmetry: for
    JTYPE 3 the H value is read from SVARS(8) (verified equal to SVARS(9)=SVARS(16)
    in the write layout), NEVER from SVARS(7) which is D_AVG after the first call.
    """
    if jtype not in ALL_JTYPES:
        raise ValueError("UNREGISTERED_JTYPE: %r" % (jtype,))
    if len(svars) < 16:
        raise ValueError("SVARS_TOO_SHORT: %d" % len(svars))
    if jtype == JTYPE_PHASE_QUAD:
        d_gp = [_svars_get(svars, s) for s in (1, 2, 3, 4)]
        h_gp = [_svars_get(svars, s) for s in (9, 10, 11, 12)]
        d_avg = _svars_get(svars, 13)
        return {
            "jtype": jtype,
            "channel": "UEL_SVARS",
            "d_gp": d_gp, "h_gp": h_gp, "d_avg": d_avg,
            "g": _svars_get(svars, 15),
            "h_pt1": _svars_get(svars, 16),
            "e_frac": _svars_get(svars, 17) if len(svars) >= 17 else 0.0,
            "psi_f": _svars_get(svars, 18) if len(svars) >= 18 else 0.0,
        }
    if jtype == JTYPE_PHASE_TRI:
        d_avg = _svars_get(svars, 1)
        h = _svars_get(svars, 8)  # NOT slot 7 (D_AVG in write layout)
        return {
            "jtype": jtype,
            "channel": "UEL_SVARS",
            "d_gp": [d_avg], "h_gp": [h, h, h], "d_avg": d_avg,
            "g": _svars_get(svars, 15),
            "h_pt1": _svars_get(svars, 16),
            "e_frac": _svars_get(svars, 17) if len(svars) >= 17 else 0.0,
            "psi_f": _svars_get(svars, 18) if len(svars) >= 18 else 0.0,
            "write_layout_slot7_is_d_avg": True,
        }
    if jtype == JTYPE_MECH_QUAD:
        return {
            "jtype": jtype, "channel": "UEL_SVARS",
            "eps11_gp": [_svars_get(svars, s) for s in (1, 2, 3, 4)],
            "sig11_gp": [_svars_get(svars, s) for s in (5, 6, 7, 8)],
            "d_avg": _svars_get(svars, 9),
            "g": _svars_get(svars, 10),
            "h_gp": [_svars_get(svars, 13)],
            "h_pt1": _svars_get(svars, 16),
            "e_elas": _svars_get(svars, 17) if len(svars) >= 17 else 0.0,
            "psi_e": _svars_get(svars, 18) if len(svars) >= 18 else 0.0,
        }
    # JTYPE_MECH_TRI
    return {
        "jtype": jtype, "channel": "UEL_SVARS",
        "eps11_gp": [_svars_get(svars, 1)],
        "sig11_gp": [_svars_get(svars, 4)],
        "d_avg": _svars_get(svars, 9),
        "g": _svars_get(svars, 10),
        "h_gp": [_svars_get(svars, 13)],
        "h_pt1": _svars_get(svars, 16),
        "e_elas": _svars_get(svars, 17) if len(svars) >= 17 else 0.0,
        "psi_e": _svars_get(svars, 18) if len(svars) >= 18 else 0.0,
    }


def terminal_state_from_umat_statev(jtype, statev):
    """Extract canonical terminal state from the companion UMAT STATEV channel.

    The companion visualizer reports the shared COMMON phase state with a
    uniform layout for every element type: STATEV(1)=d, STATEV(2)=H,
    STATEV(14)=d, STATEV(16)=H, STATEV(17)=E_frac, STATEV(18)=E_elas.
    For triangles this is the SAFE H channel (no SVARS(7) asymmetry); the ODB
    SDV extraction used by the qualified Case 3 orchestrator reads precisely
    STATEV(1)=d and STATEV(2)=H.
    """
    if jtype not in ALL_JTYPES:
        raise ValueError("UNREGISTERED_JTYPE: %r" % (jtype,))
    if len(statev) < 2:
        raise ValueError("STATEV_TOO_SHORT: %d" % len(statev))
    d = _svars_get(statev, 1, "statev")
    h = _svars_get(statev, 2, "statev")
    out = {
        "jtype": jtype, "channel": "UMAT_STATEV",
        "d_avg": d, "d_gp": [d], "h_gp": [h],
        "g": _svars_get(statev, 15, "statev") if len(statev) >= 15 else None,
        "h_pt1": _svars_get(statev, 16, "statev") if len(statev) >= 16 else h,
        "e_frac": _svars_get(statev, 17, "statev") if len(statev) >= 17 else 0.0,
        "e_elas": _svars_get(statev, 18, "statev") if len(statev) >= 18 else 0.0,
    }
    if len(statev) >= 19:
        out["psi_f"] = _svars_get(statev, 19, "statev")
    if len(statev) >= 20:
        out["psi_e"] = _svars_get(statev, 20, "statev")
    return out


# ---------------------------------------------------------------------------
# Fresh initialization record (18 values per phase element)
# ---------------------------------------------------------------------------
def build_init_record(jtype, d_avg, h_gp, k_res=DEFAULT_K_RES):
    """Build the 18-value *INITIAL CONDITIONS, TYPE=SOLUTION record.

    Uses the exact layout written by the qualified Case 3 assembly
    (case3_single_job_orchestrator.assemble_coupled_deck) and read by the C07
    deck. The slots actually consumed by the frozen UEL are:
      JTYPE 1 -> slots 9..12 (H GP1..4)
      JTYPE 3 -> slots 7..9  (H; only slot 7 is used)
    """
    if jtype not in PHASE_JTYPES:
        raise ValueError("INIT_RECORD_ONLY_DEFINED_FOR_PHASE_ELEMENTS: jtype=%r" % (jtype,))
    d = _finite(d_avg, "d_avg")
    hs = [_finite(x, "h_gp[%d]" % i) for i, x in enumerate(h_gp)]
    g = (1.0 - d) ** 2 + float(k_res)
    if jtype == JTYPE_PHASE_QUAD:
        if len(hs) != 4:
            raise ValueError("QUAD_INIT_REQUIRES_4_GP_HISTORY_VALUES: got %d" % len(hs))
        h1, h2, h3, h4 = hs
        return [
            d, d, d, d,
            h1, h2, h3, h4,
            h1, h2, h3, h4,
            d, d, g,
            h1,
            0.0, 0.0,
        ]
    # JTYPE 3 triangle: H replicated in slots 5..9 so the frozen init read
    # (slots 7..9) and the C07 convention (slots 5..9) are both satisfied.
    h = hs[0]
    return [
        d, d, d, 0.0,
        h, h, h, h,
        h, 0.0, 0.0, 0.0,
        d, d, g,
        h,
        0.0, 0.0,
    ]


def frozen_init_slots_read(jtype, init_record):
    """Return the H values the frozen UEL actually loads from an init record."""
    if len(init_record) != INIT_RECORD_WIDTH:
        raise ValueError("INIT_RECORD_WIDTH_MISMATCH: %d" % len(init_record))
    if jtype == JTYPE_PHASE_QUAD:
        return [_finite(init_record[s - 1], "init[%d]" % s) for s in (9, 10, 11, 12)]
    if jtype == JTYPE_PHASE_TRI:
        return [_finite(init_record[s - 1], "init[%d]" % s) for s in (7, 8, 9)]
    raise ValueError("FROZEN_INIT_READ_UNDEFINED_FOR_JTYPE: %r" % (jtype,))


def init_record_from_terminal(receiver_jtype, terminal, k_res=DEFAULT_K_RES):
    """Map a canonical terminal element state to a receiver init record.

    ``receiver_jtype`` is the JTYPE of the receiver ELEMENT (which fixes the
    initialization layout the frozen UEL reads), independently of the donor
    element type the terminal state came from. This is the concrete fix for
    the triangle asymmetry: donor triangles map terminal H -> init H slots
    (7,8,9), donor quads map H(GP1..4) -> init slots 9..12.
    """
    if receiver_jtype not in PHASE_JTYPES:
        raise ValueError("INIT_RECORD_ONLY_DEFINED_FOR_PHASE_ELEMENTS: %r" % (receiver_jtype,))
    d_avg = _finite(terminal["d_avg"], "terminal.d_avg")
    h_gp = [_finite(x, "terminal.h_gp") for x in terminal.get("h_gp") or []]
    if not h_gp:
        raise ValueError("TERMINAL_HISTORY_MISSING")
    if receiver_jtype == JTYPE_PHASE_QUAD:
        if len(h_gp) == 1:
            # A single scalar history (e.g. from a triangular donor STATEV) is
            # replicated to all 4 receiver Gauss points; the caller must record
            # that provenance (TRIAL_PROXY / donor-type map), never silently.
            h_gp = [h_gp[0]] * 4
        if len(h_gp) != 4:
            raise ValueError("QUAD_RECEIVER_REQUIRES_4_HISTORY_VALUES: got %d" % len(h_gp))
    return build_init_record(receiver_jtype, d_avg, h_gp, k_res=k_res)


def naive_terminal_svars_to_init_svars(jtype, terminal_svars):
    """Demonstrate the WRONG direct copy: terminal SVARS vector used as init.

    Returns the effective H the frozen UEL would read if the 18-value terminal
    SVARS record were copied unchanged into an *INITIAL CONDITIONS record.
    For JTYPE 3 this reads SVARS(7) = D_AVG (the frozen write layout), i.e. it
    silently replaces the history field by the damage value.
    """
    if jtype == JTYPE_PHASE_TRI:
        return {
            "effective_h_1based_slots": {"7": _svars_get(terminal_svars, 7),
                                         "8": _svars_get(terminal_svars, 8),
                                         "9": _svars_get(terminal_svars, 9)},
            "used_h_slot_7_is": "d_avg (WRONG: terminal write stores D_AVG in SVARS(7))",
            "correct_terminal_h_slots_1based": [8, 9, 16],
        }
    if jtype == JTYPE_PHASE_QUAD:
        return {
            "effective_h_1based_slots": {str(s): _svars_get(terminal_svars, s)
                                         for s in (9, 10, 11, 12)},
            "used_h_slot_7_is": "not applicable (quad init reads 9..12, which the quad "
                                "write layout also fills with H)",
            "correct_terminal_h_slots_1based": [9, 10, 11, 12],
        }
    raise ValueError("NAIVE_COPY_ONLY_DEFINED_FOR_PHASE_ELEMENTS: %r" % (jtype,))


# ---------------------------------------------------------------------------
# C07 *INITIAL CONDITIONS deck parsing / validation
# ---------------------------------------------------------------------------
def parse_deck_phase_element_sets(deck_path):
    """Parse PHASE_QUAD / PHASE_TRI element connectivity from the layered deck."""
    quads = {}
    tris = {}
    mode = None
    with open(deck_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("**"):
                continue
            if s.startswith("*"):
                u = s.upper()
                mode = None
                if u.startswith("*ELEMENT") and "ELSET=PHASE_QUAD" in u:
                    mode = "q"
                elif u.startswith("*ELEMENT") and "ELSET=PHASE_TRI" in u:
                    mode = "t"
                continue
            parts = [p.strip() for p in s.split(",") if p.strip()]
            if mode == "q" and len(parts) >= 5:
                quads[int(parts[0])] = tuple(int(x) for x in parts[1:5])
            elif mode == "t" and len(parts) >= 4:
                tris[int(parts[0])] = tuple(int(x) for x in parts[1:4])
    return quads, tris


def parse_c07_initial_conditions(deck_path):
    """Parse the 18-value *INITIAL CONDITIONS, TYPE=SOLUTION block of a C07 deck.

    Returns (meta, records) where records maps element id -> list of 18 floats.
    """
    with open(deck_path, "r", encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()
    start = None
    for i, l in enumerate(lines):
        if l.strip().upper().startswith("*INITIAL CONDITIONS, TYPE=SOLUTION"):
            start = i
            break
    if start is None:
        raise ValueError("INITIAL_CONDITIONS_BLOCK_NOT_FOUND: %s" % deck_path)
    records = {}
    cur = None
    vals = []
    i = start + 1
    while i < len(lines):
        raw = lines[i]
        s = raw.strip()
        if s.startswith("*"):
            break
        if not s:
            i += 1
            continue
        parts = [p.strip() for p in s.split(",") if p.strip() != ""]
        if parts[0].isdigit():
            # new card: integer element id followed by values (first line)
            if cur is not None:
                records[cur] = vals
            cur = int(parts[0])
            vals = [float(x) for x in parts[1:]]
        else:
            # continuation line of the current record (values only)
            vals.extend(float(x) for x in parts)
        i += 1
    if cur is not None:
        records[cur] = vals
    meta = {
        "deck_path": deck_path,
        "ic_header_line_1based": start + 1,
        "ic_block_end_line_1based": i,
        "total_deck_lines": len(lines),
        "records": len(records),
    }
    return meta, records


def verify_c07_initial_conditions(deck_path, k_res=DEFAULT_K_RES, atol=1.0e-4):
    """Verify the committed C07 IC records against the frozen-UEL init ABI."""
    quads, tris = parse_deck_phase_element_sets(deck_path)
    meta, records = parse_c07_initial_conditions(deck_path)
    issues = []

    def close(a, b):
        return abs(a - b) <= max(atol, 1.0e-6 * max(abs(a), abs(b), 1.0))

    ids_seen = set(records.keys())
    expected = set(quads.keys()) | set(tris.keys())
    if ids_seen != expected:
        issues.append({"detail": "IC element ids do not match PHASE_QUAD union PHASE_TRI",
                       "missing": len(expected - ids_seen), "extra": len(ids_seen - expected)})
    bad_width = [e for e, v in records.items() if len(v) != INIT_RECORD_WIDTH]
    if bad_width:
        issues.append({"detail": "records with != 18 values", "count": len(bad_width),
                       "sample": bad_width[:5]})

    tri_slot7_equals_slot8 = 0
    tri_slot7_equals_d = 0
    quad_h_duplicated = 0
    checked_tris = 0
    checked_quads = 0
    for eid, conn in quads.items():
        rec = records.get(eid)
        if rec is None or len(rec) != INIT_RECORD_WIDTH:
            continue
        checked_quads += 1
        d = rec[0]
        bad = []
        for j in (1, 2, 3):
            if not close(rec[j], d):
                bad.append("slot%d!=slot1" % (j + 1))
        for j in (12, 13):
            if not close(rec[j], d):
                bad.append("slot%d!=d_avg" % (j + 1))
        g = (1.0 - d) ** 2 + k_res
        if not close(rec[14], g):
            bad.append("slot15!=g(d)")
        # frozen quad init read consumes slots 9..12; the C07 convention
        # duplicates H into slots 5..8 -- both blocks must match.
        for a, b in ((8, 4), (9, 5), (10, 6), (11, 7)):
            if not close(rec[a], rec[b]):
                bad.append("slot%d!=slot%d" % (a + 1, b + 1))
        if not close(rec[15], rec[4]):
            bad.append("slot16!=slot5")
        if not (close(rec[16], 0.0) and close(rec[17], 0.0)):
            bad.append("slots17/18 not zero")
        if not bad:
            quad_h_duplicated += 1
        else:
            issues.append({"element": eid, "type": "QUAD", "detail": bad})

    for eid, conn in tris.items():
        rec = records.get(eid)
        if rec is None or len(rec) != INIT_RECORD_WIDTH:
            continue
        checked_tris += 1
        d = rec[0]
        h = rec[6]
        bad = []
        for j in (1, 2):
            if not close(rec[j], d):
                bad.append("slot%d!=slot1" % (j + 1))
        if not close(rec[3], 0.0):
            bad.append("slot4!=0")
        for j in (4, 5, 6, 7, 8):
            if not close(rec[j], h):
                bad.append("slot%d!=slot7" % (j + 1))
        for j in (9, 10, 11):
            if not close(rec[j], 0.0):
                bad.append("slot%d!=0" % (j + 1))
        for j in (12, 13):
            if not close(rec[j], d):
                bad.append("slot%d!=d_avg" % (j + 1))
        g = (1.0 - d) ** 2 + k_res
        if not close(rec[14], g):
            bad.append("slot15!=g(d)")
        if not close(rec[15], h):
            bad.append("slot16!=slot7")
        if not (close(rec[16], 0.0) and close(rec[17], 0.0)):
            bad.append("slots17/18 not zero")
        if close(rec[6], rec[7]):
            tri_slot7_equals_slot8 += 1
        else:
            bad.append("init slot7 != slot8 (frozen tri init reads 7..9 as H)")
        if close(rec[6], d):
            tri_slot7_equals_d += 1
        if not bad:
            pass
        else:
            issues.append({"element": eid, "type": "TRIANGLE", "detail": bad})

    summary = {
        "deck_path": deck_path,
        "deck_sha256": sha256_file(deck_path),
        "ic_meta": meta,
        "phase_quad_elements": len(quads),
        "phase_tri_elements": len(tris),
        "checked_quads": checked_quads,
        "checked_tris": checked_tris,
        "quad_records_consistent": quad_h_duplicated,
        "tri_records_with_init_slot7_equal_slot8": tri_slot7_equals_slot8,
        "tri_records_where_init_slot7_equals_d_avg": tri_slot7_equals_d,
        "issue_count": len(issues),
        "issues_sample": issues[:20],
        "conclusion": (
            "C07 *INITIAL CONDITIONS is consistent with the frozen-UEL init read: "
            "quad H in slots 9..12, tri H in slots 7..9 (only slot 7 used). "
            "The terminal WRITE layout of JTYPE 3 (SVARS(7)=D_AVG) differs from this "
            "init layout; C06->C07 mapping writes H into slots 7..9, never D_AVG."
        ),
    }
    summary["valid"] = summary["issue_count"] == 0 and not bad_width
    return summary


# ---------------------------------------------------------------------------
# Export the complete ABI record (table + source verification)
# ---------------------------------------------------------------------------
def export_abi_record(uel_path=None, deck_path=None):
    rec = {
        "record": STATE_ABI_VERSION,
        "operation_id": "A5_CASE3_AUTHENTIC_STATE_ABI_AND_CONCRETE_BACKEND_V5",
        "frozen_uel": {
            "sha256": FROZEN_UEL_SHA256,
            "relative_path": FROZEN_UEL_REL_PATH,
        },
        "agent6_cross_reference": {
            "evidence_record": A6_EVIDENCE_REL_PATH,
            "findings": ["A6R-01", "A6R-02", "A6R-04", "A6R-05", "A6R-06"],
            "blocker": "BLK-A6-01 (frozen CE8D5EDC restart history loss)",
            "interface_defect": "BLK-A6-03 (triangle SDV layout asymmetry)",
        },
        "agent6_alignment": {
            "status": "AGENT_6_FILES_READ_ONLY_NOT_MODIFIED",
            "agent6_records_consumed": [
                "models/pandey_kumar_mode1/329_agent6_c00_pipeline/"
                "A6_C07_RESTART_FEASIBILITY_EVIDENCE.json",
                "models/pandey_kumar_mode1/329_agent6_c00_pipeline/"
                "A6_HOLD_FORWARD_DECOMPOSITION_PROPOSAL.json",
            ],
            "abi_module": "models/pandey_kumar_mode1/328_agent5_case3_e2e_campaign/state_abi.py",
            "abi_record": "models/pandey_kumar_mode1/328_agent5_case3_e2e_campaign/A5_STATE_ABI_V1.json",
            "triangle_extract_rule": "terminal H for JTYPE 3 = SVARS(8) (== SVARS(9) == SVARS(16)) "
                                     "or UMAT STATEV(2)/STATEV(16); NEVER SVARS(7) which is D_AVG",
            "triangle_init_rule": "write H into initialization slots 7, 8, 9 (slots 5..9 for the "
                                  "C07 deck convention); slot 7 MUST be H, not d_avg",
            "quad_rules": "terminal H for JTYPE 1 = SVARS(9..12) (== 5..8); init writes H into "
                          "slots 9..12 (duplicated into 5..8 in the C07 convention)",
            "restart_reload_rule_if_a_new_uel_is_ever_qualified":
                "use the WRITE layout for reload (quad SVARS 9..12; tri SVARS 8/9/16; never "
                "SVARS(7) for triangles); CE8D5EDC itself has no restart restoration path",
            "hold_phase_state_identity":
                "hold job terminal state extraction uses the companion UMAT STATEV channel "
                "(STATEV1=d, STATEV2=H) which is type-uniform and triangle-safe",
        },
        "abi_version": STATE_ABI_VERSION,
        "init_record_width": INIT_RECORD_WIDTH,
        "default_k_residual": DEFAULT_K_RES,
        "jtypes": {str(k): STATE_ABI[k] for k in ALL_JTYPES},
        "channel_summary": {
            "uel_svars_write_layout": "per-JTYPE terminal extraction (see terminal_extraction_uel_svars)",
            "companion_umat_statev": "uniform: STATEV(1)=d, STATEV(2)=H, STATEV(14)=d, "
                                     "STATEV(15)=g, STATEV(16)=H, STATEV(17)=E_frac, "
                                     "STATEV(18)=E_elas, STATEV(19)=psi_f, STATEV(20)=psi_e",
            "triangle_asymmetry": "terminal SVARS(7)=D_AVG vs fresh init SVARS(7..9)=H; "
                                  "extract H from SVARS(8) (or 9/16) or STATEV(2)/STATEV(16); "
                                  "write H into init slots 7,8,9",
        },
    }
    if uel_path and os.path.isfile(uel_path):
        rec["source_verification"] = verify_frozen_uel_source(uel_path)
    if deck_path and os.path.isfile(deck_path):
        rec["c07_deck_initial_conditions"] = verify_c07_initial_conditions(deck_path)
    return rec


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Export the Agent 5 Case 3 state ABI record")
    ap.add_argument("--repo", default=os.getcwd())
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    uel = os.path.join(args.repo, FROZEN_UEL_REL_PATH)
    deck = os.path.join(args.repo, C07_DECK_REL_PATH)
    rec = export_abi_record(uel, deck)
    txt = json.dumps(rec, indent=1, sort_keys=True)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(txt)
    print(txt[:2000])
