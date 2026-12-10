# -*- coding: utf-8 -*-
"""
Independent Full-Precision Production Qualification Audit for Option-A Case 3 SOLVE (1427503.mmaster02):
  - Verifies solver completion, zero Abaqus errors, zero LOP2 rejections, and zero rollback leaks.
  - Parses raw D22.15 ASCII .fil, ES24.16E3 uel_rollback_snapshots.csv, .dat, .msg, .sta, uel_*.csv,
    and read-only odb_extracted_1427503.json.
  - Reconstructs full-precision U_total = U_mapped + U_fil_incr across all 12 accepted increments,
    runs full 7-residual equilibrium checks, GP history-law verification (42,410 GPs x 12 states),
    nodal irreversibility checks, connected crack-front progression, and work-energy accounting.
  - Compares production Abaqus *STATIC displacement-controlled trajectory against Hold and all
    five offline equilibrated states (0.2, 0.4, 0.6, 0.8, 1.0), plus the earlier single-step candidate.
"""

from __future__ import division, print_function

import os

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

import csv
import hashlib
import json
import math
import re
import sys
import time
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.validation import continue_1427382_substeps4_5 as c45  # noqa: E402
from scripts.validation import generate_1427139_forensics_and_figure as gf  # noqa: E402
from scripts.validation import resolve_qa07_to_qa10_and_donor_212 as qa  # noqa: E402
from scripts.validation import verify_n3_early_r1_preflight_qa15_to_qa17 as v  # noqa: E402

SOLVE_DIR = REPO_ROOT / "models" / "pandey_kumar_mode1" / "312_method_c_case3_n2_n3_hpc" / "n3_early_r1_dc_qual"
INP_DC = SOLVE_DIR / "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.inp"
UEL_SRC = SOLVE_DIR / "f42_mixed_uel_v3_r2_incr_u.for"
EV_DIR = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427503_dc_qual_solve"

PRIOR_EV = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_n3_early_r1_solve"
STEP3_EV = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_substep3_budget_diag"
S45_EV = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_substeps4_5"

RAW_TEMP_DIR = Path(os.environ.get("TEMP", str(Path.home()))) / "1427503_raw"
RAW_FIL = RAW_TEMP_DIR / "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.fil"
RAW_SNAP = RAW_TEMP_DIR / "uel_rollback_snapshots.csv"
RAW_ODB_JSON = RAW_TEMP_DIR / "odb_extracted_1427503.json"

EXPECTED_HASHES = {
    "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.inp": (INP_DC, "46C39C5F215718E598E6BDFE7D82A5117DC26BC4EF280FF433D350D9D5383504"),
    "f42_mixed_uel_v3_r2_incr_u.for": (UEL_SRC, "244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696"),
    "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.fil": (RAW_FIL, "F684571BB8E822800D10D3E5364A1F599735716FB71060F085A37D15446D8714"),
    "uel_rollback_snapshots.csv": (RAW_SNAP, "CF7054D57EC183A216035DF5954B77053F25ABEEF5E3BC67579A658E37F19689"),
    "odb_extracted_1427503.json": (RAW_ODB_JSON, "EA569C3EC49C76D89610522BAE75D84F0BC807492293970DE40B45BB55A1BDE7"),
    "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.sta": (EV_DIR / "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL_sta.txt", "DE9BF2F638A3CB3FF483F1C0DB5B2874B538A4F9C6C5630323BE8B72F4531D56"),
    "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.dat": (EV_DIR / "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL_dat.txt", "19B18F087F02D1D155DBCDB386E5891E5B857872441EA06A3BEB03E1DBF6042F"),
    "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.msg": (EV_DIR / "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL_msg.txt", "4C2ACA7CDB64DE84FDFB5181F7A1EB195E10970162A6420FA2369E02A9BCE50D"),
    "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL_exec_record.json": (EV_DIR / "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL_exec_record.json", "D9860AF9A265DC411EBCD6BAA805966A9B01C2E8067E5DA5457BE3062CF9A323"),
    "uel_u5_state_audit.csv": (EV_DIR / "uel_u5_state_audit.csv", "2A0C04EA35372DCFE8F59972B8BDFD9D445ADE3EF1A01604522F13A4764928E1"),
    "uel_commit_rollback_audit.csv": (EV_DIR / "uel_commit_rollback_audit.csv", "EAA43AC001EB0BC0A0BB98102C0F720BDE76B21ED83D308F687F24E90019CC3F"),
    "uel_energy_balance.csv": (EV_DIR / "uel_energy_balance.csv", "C4D7EBD91CFF692BBCA94C28A822C4CF1860DEC4DC4973465EBA90B497F53938"),
    "Hold_EQ_NPZ": (Path(v.EQ_NPZ_PATH), "890D1B11ECD21CC7D53990372186C7A49031035875FDDE3DE42100EF0796C55F"),
    "Substep1_NPZ": (PRIOR_EV / "continuity_1427382_step_01.npz", None),
    "Substep2_NPZ": (PRIOR_EV / "continuity_1427382_step_02.npz", "02E84E7F858FDCD58388608594F67824A0FFB601BD9DB501002041A42C53C80F"),
    "Substep3_NPZ": (STEP3_EV / "substep3_budget_1427382_candidate.npz", "967D57F85ABBC8EC963F46E5FB4708927817217AE502ED6B24C85C80CB5FDD79"),
    "Substep4_NPZ": (S45_EV / "substep4_1427382_accepted.npz", "0259BAD97A4F70DADE56544825B19BE7368C4D065ABA6DCBF5072A9F965C672D"),
    "Substep5_NPZ": (S45_EV / "substep5_1427382_accepted.npz", "132E16619A5AB9302C38AC6D34B9B06D7E5462F37F12DD48C46560B45EAA45F7"),
    "SingleStep_NPZ": (PRIOR_EV / "damped_monolithic_1427382_candidate.npz", "2200688FE59C222326CEBB9323231741CDDFC2E1F265B75AE15523CD15FB8390"),
}

HOLD_RF2_REF = 3.0367920504152033
HOLD_ETOT_REF = 0.08230858190058982
TERM_RF2_REF = 3.0460389793220974
TERM_ETOT_REF = 0.08384576042925543
TERM_TIP_REF = 14.5337866375


def sha256_file_upper(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def _read_int(s, p):
    w = int(s[p + 1 : p + 3])
    return int(s[p + 3 : p + 3 + w]), p + 3 + w


def _fil_records(path):
    with open(path, "r", encoding="utf-8") as f:
        buf = ""
        while True:
            chunk = f.read(4 * 1024 * 1024)
            if not chunk:
                break
            parts = (buf + chunk.replace("\n", "").replace("\r", "")).split("*")
            buf = parts.pop()
            for rec in parts:
                if rec:
                    yield rec
        if buf:
            yield buf


def parse_fil_states(path, all_nids, nid_to_idx):
    n_nodes = len(all_nids)
    key = None
    u = None
    lpf = None
    seen = set()
    states = []
    for rec in _fil_records(path):
        if not rec.startswith("I"):
            continue
        try:
            _, p = _read_int(rec, 0)
            if p >= len(rec) or rec[p] != "I":
                continue
            code, p = _read_int(rec, p)
        except (ValueError, IndexError):
            continue
        if code not in (2000, 101):
            continue
        ints = []
        floats = []
        while p < len(rec):
            c = rec[p]
            if c == "I":
                x, p = _read_int(rec, p)
                ints.append(x)
            elif c == "D":
                floats.append(float(rec[p + 1 : p + 23].replace("D", "E").replace("d", "E")))
                p += 23
            elif c == "A":
                p += 9
            else:
                p += 1
        if code == 2000:
            if key is not None:
                assert len(seen) == n_nodes, (key, len(seen), n_nodes)
                states.append((key, u, lpf))
            assert len(ints) >= 3 and len(floats) >= 5
            key = (int(ints[1]), int(ints[2]))
            lpf = float(floats[4])
            u = np.zeros((n_nodes, 2), dtype=np.float64)
            seen = set()
        elif key is not None and ints and ints[0] in nid_to_idx:
            nid = int(ints[0])
            assert len(floats) >= 2 and nid not in seen
            seen.add(nid)
            u[nid_to_idx[nid], :] = floats[:2]
    if key is not None:
        assert len(seen) == n_nodes, (key, len(seen), n_nodes)
        states.append((key, u, lpf))
    return states


def parse_dat_rp_outputs(path):
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    pat = re.compile(
        r"STEP\s+(\d+)\s+INCREMENT\s+(\d+)\s+SUMMARY.*?"
        r"TIME INCREMENT COMPLETED\s+([0-9E+\-.]+)\s*,\s*FRACTION OF STEP COMPLETED\s+([0-9E+\-.]+).*?"
        r"STEP TIME COMPLETED\s+([0-9E+\-.]+)\s*,\s*TOTAL TIME COMPLETED\s+([0-9E+\-.]+).*?"
        r"999999\s+([0-9E+\-.]+)\s+([0-9E+\-.]+)",
        re.S,
    )
    out = {}
    # Note: in NODE PRINT table under STEP k INCREMENT m SUMMARY, Abaqus prints:
    # STEP k SUMMARY header appears once before Step k, or "STEP k  INCREMENT m" appears earlier.
    # Let's parse block by block using INCREMENT SUMMARY + preceding STEP/INCREMENT context cleanly.
    cur_step = 0
    lines = text.splitlines()
    for i, ln in enumerate(lines):
        m_hdr = re.search(r"STEP\s+(\d+)\s+INCREMENT\s+(\d+)", ln)
        if m_hdr and "TIME COMPLETED IN THIS STEP" in lines[i + 1] if i + 1 < len(lines) else False:
            cur_step = int(m_hdr.group(1))
        if re.match(r"^\s+INCREMENT\s+(\d+)\s+SUMMARY\s*$", ln):
            inc = int(re.match(r"^\s+INCREMENT\s+(\d+)\s+SUMMARY\s*$", ln).group(1))
            dt = st = tt = None
            u2 = rf2 = None
            for j in range(i + 1, min(i + 35, len(lines))):
                s = lines[j]
                if "TIME INCREMENT COMPLETED" in s:
                    m2 = re.search(r"TIME INCREMENT COMPLETED\s+([0-9E+\-.]+)", s)
                    if m2:
                        dt = float(m2.group(1))
                if "STEP TIME COMPLETED" in s:
                    m3 = re.search(r"STEP TIME COMPLETED\s+([0-9E+\-.]+)\s*,\s*TOTAL TIME COMPLETED\s+([0-9E+\-.]+)", s)
                    if m3:
                        st = float(m3.group(1))
                        tt = float(m3.group(2))
                m_rp = re.match(r"^\s*999999\s+([0-9E+\-.]+)\s+([0-9E+\-.]+)\s*$", s)
                if m_rp:
                    u2 = float(m_rp.group(1))
                    rf2 = float(m_rp.group(2))
                    break
            assert u2 is not None and rf2 is not None, (cur_step, inc)
            out[(cur_step, inc)] = {
                "dt": dt,
                "step_time": st,
                "total_time": tt,
                "u2_incr_mm": u2,
                "rf2_kN": rf2,
            }
    return out


def parse_sta(path):
    rows = []
    for ln in Path(path).read_text(encoding="utf-8").splitlines():
        m = re.match(
            r"^\s*(\d+)\s+(\d+)\s+(\d+[A-Z]?)\s+(\d+)\s+(\d+)\s+(\d+)\s+"
            r"([0-9E+\-.]+)\s+([0-9E+\-.]+)\s+([0-9E+\-.]+)\s*$",
            ln,
        )
        if m:
            rows.append(
                {
                    "step": int(m.group(1)),
                    "inc": int(m.group(2)),
                    "attempt": m.group(3),
                    "severe_discon": int(m.group(4)),
                    "equil_iters": int(m.group(5)),
                    "total_iters": int(m.group(6)),
                    "total_time": float(m.group(7)),
                    "step_time": float(m.group(8)),
                    "dt": float(m.group(9)),
                }
            )
    return rows


def parse_rollback_snapshots(path, phase_nid_to_idx, qi, ti, n_phase, n_quad, n_tri):
    """Stream all LOP1_BEFORE_RESTORE, LOP1_AFTER_RESTORE, and LOP2_COMMIT events."""
    events_in_order = []
    cur = None

    def new_buf():
        return {
            "d_trial": np.empty(n_phase, dtype=np.float64),
            "d_comm": np.empty(n_phase, dtype=np.float64),
            "lb_comm": np.empty(n_phase, dtype=np.float64),
            "ub_comm": np.empty(n_phase, dtype=np.float64),
            "lam_trial": np.empty(n_phase, dtype=np.float64),
            "lam_comm": np.empty(n_phase, dtype=np.float64),
            "hq_trial": np.empty((n_quad, 4), dtype=np.float64),
            "hq_comm": np.empty((n_quad, 4), dtype=np.float64),
            "ht_trial": np.empty(n_tri, dtype=np.float64),
            "ht_comm": np.empty(n_tri, dtype=np.float64),
            "n_seen": 0,
            "q_seen": 0,
            "t_seen": 0,
        }

    with open(path, "r", encoding="utf-8") as f:
        next(f)
        for line in f:
            p = line.split(",")
            tag = (p[0].strip(), int(p[1]), int(p[2]), int(p[3]), int(p[4]))
            if cur is None or cur[0] != tag:
                if cur is not None:
                    assert cur[1]["n_seen"] == n_phase and cur[1]["q_seen"] == n_quad * 4 and cur[1]["t_seen"] == n_tri
                    events_in_order.append(cur)
                cur = (tag, new_buf())
            buf = cur[1]
            kind = p[5].strip()
            if kind == "NODE":
                idx = phase_nid_to_idx[int(p[7])]
                buf["d_trial"][idx] = float(p[8])
                buf["d_comm"][idx] = float(p[9])
                buf["lb_comm"][idx] = float(p[10])
                buf["ub_comm"][idx] = float(p[11])
                buf["lam_trial"][idx] = float(p[12])
                buf["lam_comm"][idx] = float(p[13])
                buf["n_seen"] += 1
            elif kind == "GP":
                eid = int(p[6])
                kpt = int(p[7])
                htr = float(p[8])
                hcm = float(p[9])
                if eid in qi:
                    buf["hq_trial"][qi[eid], kpt - 1] = htr
                    buf["hq_comm"][qi[eid], kpt - 1] = hcm
                    buf["q_seen"] += 1
                elif eid in ti:
                    assert kpt == 1
                    buf["ht_trial"][ti[eid]] = htr
                    buf["ht_comm"][ti[eid]] = hcm
                    buf["t_seen"] += 1
                else:
                    raise ValueError("Unknown element id in GP snapshot: %s" % eid)
            else:
                raise ValueError("Unknown Kind: %s" % kind)
    if cur is not None:
        assert cur[1]["n_seen"] == n_phase and cur[1]["q_seen"] == n_quad * 4 and cur[1]["t_seen"] == n_tri
        events_in_order.append(cur)
    return events_in_order


def check_rollback_integrity(events_in_order, hq_init, ht_init, lb_init, d_init, lam_init):
    """Verify every LOP1_BEFORE_RESTORE / LOP1_AFTER_RESTORE pair leaves committed arrays unchanged."""
    last_comm = {
        "d_comm": d_init.copy(),
        "lb_comm": lb_init.copy(),
        "lam_comm": lam_init.copy(),
        "hq_comm": hq_init.copy(),
        "ht_comm": ht_init.copy(),
    }
    rollbacks = []
    commits = []
    i = 0
    while i < len(events_in_order):
        tag, buf = events_in_order[i]
        ev, step, inc, att, rb = tag
        if ev == "LOP2_COMMIT":
            commits.append((tag, buf))
            last_comm = {
                "d_comm": buf["d_comm"].copy(),
                "lb_comm": buf["lb_comm"].copy(),
                "lam_comm": buf["lam_comm"].copy(),
                "hq_comm": buf["hq_comm"].copy(),
                "ht_comm": buf["ht_comm"].copy(),
            }
            i += 1
        elif ev == "LOP1_BEFORE_RESTORE":
            assert i + 1 < len(events_in_order)
            tag_after, buf_after = events_in_order[i + 1]
            assert tag_after == ("LOP1_AFTER_RESTORE", step, inc, att, rb), (tag, tag_after)
            max_trial_delta_h = float(
                max(
                    np.max(np.abs(buf["hq_trial"] - last_comm["hq_comm"])),
                    np.max(np.abs(buf["ht_trial"] - last_comm["ht_comm"])),
                )
            )
            max_after_hq_diff = float(np.max(np.abs(buf_after["hq_comm"] - last_comm["hq_comm"])))
            max_after_ht_diff = float(np.max(np.abs(buf_after["ht_comm"] - last_comm["ht_comm"])))
            max_after_htrial_diff = float(
                max(
                    np.max(np.abs(buf_after["hq_trial"] - last_comm["hq_comm"])),
                    np.max(np.abs(buf_after["ht_trial"] - last_comm["ht_comm"])),
                )
            )
            max_after_d_diff = float(np.max(np.abs(buf_after["d_comm"] - last_comm["d_comm"])))
            max_after_lb_diff = float(np.max(np.abs(buf_after["lb_comm"] - last_comm["lb_comm"])))
            max_after_lam_diff = float(np.max(np.abs(buf_after["lam_comm"] - last_comm["lam_comm"])))
            is_post_commit = len(commits) > 0
            tol_h = 0.0 if is_post_commit else 1.0e-13
            tol_n = 0.0 if is_post_commit else 1.0e-14
            rollbacks.append(
                {
                    "step": step,
                    "inc": inc,
                    "attempt": att,
                    "rollback_count": rb,
                    "compared_against": "PRIOR_LOP2_COMMIT_CSV" if is_post_commit else "PRE_JOB_EQ_NPZ_INP_SERIALIZED",
                    "max_rejected_trial_h_excursion": max_trial_delta_h,
                    "max_restored_hq_comm_diff": max_after_hq_diff,
                    "max_restored_ht_comm_diff": max_after_ht_diff,
                    "max_restored_h_trial_vs_prev_comm_diff": max_after_htrial_diff,
                    "max_restored_d_comm_diff": max_after_d_diff,
                    "max_restored_lb_comm_diff": max_after_lb_diff,
                    "max_restored_lam_comm_diff": max_after_lam_diff,
                    "rollback_integrity_pass": (
                        max_after_hq_diff <= tol_h
                        and max_after_ht_diff <= tol_h
                        and max_after_htrial_diff <= tol_h
                        and max_after_d_diff <= tol_n
                        and max_after_lb_diff <= tol_n
                        and max_after_lam_diff <= tol_n
                    ),
                }
            )
            i += 2
        else:
            raise ValueError("Unexpected event ordering: %s" % (tag,))
    return rollbacks, commits


def compare_state_arrays(name, abq_u, abq_d, abq_hq, abq_ht, abq_rf2, abq_e_elas, abq_e_frac, abq_e_tot, abq_tip,
                         ref_u, ref_d, ref_hq, ref_ht, ref_rf2, ref_e_elas, ref_e_frac, ref_e_tot, ref_tip, pidx):
    du = abq_u - ref_u
    dd = abq_d[pidx] - ref_d[pidx]
    dhq = abq_hq - ref_hq
    dht = abq_ht - ref_ht
    l2_d = float(np.linalg.norm(dd) / max(float(np.linalg.norm(ref_d[pidx])), 1e-30))
    l2_u = float(np.linalg.norm(du) / max(float(np.linalg.norm(ref_u)), 1e-30))
    return {
        "label": name,
        "rf2_abq_kN": float(abq_rf2),
        "rf2_ref_kN": float(ref_rf2),
        "rf2_diff_kN": float(abq_rf2 - ref_rf2),
        "rf2_rel_pct": float(100.0 * (abq_rf2 - ref_rf2) / ref_rf2),
        "e_elas_abq_kNmm": float(abq_e_elas),
        "e_elas_ref_kNmm": float(ref_e_elas),
        "e_elas_rel_pct": float(100.0 * (abq_e_elas - ref_e_elas) / ref_e_elas),
        "e_frac_abq_kNmm": float(abq_e_frac),
        "e_frac_ref_kNmm": float(ref_e_frac),
        "e_frac_rel_pct": float(100.0 * (abq_e_frac - ref_e_frac) / ref_e_frac),
        "e_total_abq_kNmm": float(abq_e_tot),
        "e_total_ref_kNmm": float(ref_e_tot),
        "e_total_rel_pct": float(100.0 * (abq_e_tot - ref_e_tot) / ref_e_tot),
        "max_abs_d_diff": float(np.max(np.abs(dd))),
        "rel_l2_d_diff": l2_d,
        "max_abs_u_diff_mm": float(np.max(np.abs(du))),
        "rel_l2_u_diff": l2_u,
        "max_abs_h_diff": float(max(np.max(np.abs(dhq)), np.max(np.abs(dht)))),
        "tip_x_abq_mm": float(abq_tip),
        "tip_x_ref_mm": float(ref_tip),
        "tip_x_diff_mm": float(abq_tip - ref_tip),
    }


def main():
    t0 = time.monotonic()
    EV_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Cryptographic SHA-256 verification
    hashes = {}
    for label, (path, expected) in EXPECTED_HASHES.items():
        if not path.exists():
            raise FileNotFoundError("Missing artifact %s: %s" % (label, path))
        actual = sha256_file_upper(path)
        if expected is not None and actual != expected:
            raise AssertionError("SHA-256 mismatch for %s: %s != %s" % (label, actual, expected))
        hashes[label] = actual

    # 2. Load logs and verify execution outcome
    exec_rec = json.loads((EV_DIR / "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL_exec_record.json").read_text(encoding="utf-8"))
    assert exec_rec["returncode"] == 0
    assert exec_rec["unique_accepted_increments_observed"] == 12
    msg_txt = (EV_DIR / "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL_msg.txt").read_text(encoding="utf-8")
    assert "THE ANALYSIS HAS BEEN COMPLETED" in msg_txt
    assert "0  ERROR MESSAGES" in msg_txt
    sta_rows = parse_sta(EV_DIR / "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL_sta.txt")
    dat_rp = parse_dat_rp_outputs(EV_DIR / "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL_dat.txt")
    odb_raw = json.loads(RAW_ODB_JSON.read_text(encoding="utf-8"))

    with open(EV_DIR / "uel_commit_rollback_audit.csv", "r", encoding="utf-8") as fh:
        commit_audit_rows = list(csv.DictReader(fh))
    lop2_rows = [r for r in commit_audit_rows if r["Event"].strip() == "LOP2_COMMIT"]
    assert len(lop2_rows) == 12

    with open(EV_DIR / "uel_energy_balance.csv", "r", encoding="utf-8") as fh:
        uel_energy_rows = list(csv.DictReader(fh))
    assert len(uel_energy_rows) == 12

    with open(EV_DIR / "uel_u5_state_audit.csv", "r", encoding="utf-8") as fh:
        uel_u5_rows = list(csv.DictReader(fh))
    assert len(uel_u5_rows) == 12

    # 3. Parse mesh & build sparse FE model directly from immutable SOLVE deck
    mesh = v.sl.parse_case3_mesh_and_sets_from_inp(str(INP_DC))
    nodes, quads, tris, nsets = mesh["nodes"], mesh["quads"], mesh["tris"], mesh["nsets"]
    mod = v.pr.build_sparse_model(nodes, quads, tris, nsets, v.pr.PROPS_MAT)
    all_nids = mod["all_nids"]
    ix = mod["nid_to_idx"]
    fixed_dofs = set()
    for sname in ("N_LOWER_HOLE", "N_UPPER_HOLE", "N_RP"):
        for nid in nsets[sname]:
            fixed_dofs.update((2 * ix[int(nid)], 2 * ix[int(nid)] + 1))
    free = np.array([k for k in range(2 * len(all_nids)) if k not in fixed_dofs], dtype=np.int64)
    pidx = mod["phase_idx"]
    phase_nids = mod["phase_nids"]
    pn_to_idx = {int(n): i for i, n in enumerate(phase_nids)}
    qi = {int(e): i for i, e in enumerate(mod["q_eids"])}
    ti = {int(e): i for i, e in enumerate(mod["t_eids"])}
    rp_nid = int(nsets["N_RP"][0])
    n_all = len(all_nids)
    n_phase = len(phase_nids)
    n_quad = len(mod["q_eids"])
    n_tri = len(mod["t_eids"])

    # Load baseline Hold EQ_NPZ & TRANS_NPZ
    zt = np.load(v.TRANS_NPZ_PATH)
    ze = np.load(v.EQ_NPZ_PATH)
    assert [int(n) for n in ze["all_nids"]] == [int(n) for n in all_nids]
    assert [int(n) for n in ze["phase_nids"]] == [int(n) for n in phase_nids]
    u_base = np.asarray(ze["u_eq"], dtype=np.float64)
    assert np.max(np.abs(u_base - np.asarray(zt["u_mapped"], dtype=np.float64))) == 0.0

    # Map initial GP histories H_mapped & initial phase/lb arrays
    hm_dict = {(int(e), int(k)): float(val) for e, k, val in zip(ze["gp_eids"], ze["gp_kpts"], ze["h_mapped"])}
    hq_init = np.array([[hm_dict[(int(e), g)] for g in range(1, 5)] for e in mod["q_eids"]], dtype=np.float64)
    ht_init = np.array([hm_dict[(int(e), 1)] for e in mod["t_eids"]], dtype=np.float64)
    d_init = np.asarray(ze["d_eq"], dtype=np.float64)
    lb_init = np.asarray(ze["lb_mapped_conservative"], dtype=np.float64)
    lam_init = np.asarray(ze["lam_eq"], dtype=np.float64)

    # 4. Parse full-precision D22.15 FIL displacements & ES24.16E3 rollback snapshots
    fil_states = parse_fil_states(RAW_FIL, all_nids, ix)
    assert len(fil_states) == 12
    snap_events = parse_rollback_snapshots(RAW_SNAP, pn_to_idx, qi, ti, n_phase, n_quad, n_tri)
    rollbacks, commits = check_rollback_integrity(snap_events, hq_init, ht_init, lb_init, d_init, lam_init)
    assert len(commits) == 12
    assert all(rb["rollback_integrity_pass"] for rb in rollbacks)

    # Flatten Step-1-Hold (inc 1) + Step-2-Advance (inc 1..11) ODB frames
    odb_frames = {}
    for fr in odb_raw["steps"]["Step-1-Hold"]:
        if fr["increment"] == 1:
            odb_frames[(1, 1)] = fr
    for fr in odb_raw["steps"]["Step-2-Advance"]:
        if fr["increment"] >= 1:
            odb_frames[(2, int(fr["increment"]))] = fr
    assert len(odb_frames) == 12

    # 5. Audit every single one of the 12 accepted increments
    hq_prev = hq_init.copy()
    ht_prev = ht_init.copy()
    d_prev_full = np.zeros(n_all, dtype=np.float64)
    d_prev_full[pidx] = lb_init
    lb_prev_full = d_prev_full.copy()

    prev_u2_total = float(u_base[ix[rp_nid], 1])
    prev_rf2_recon = None
    cum_signed_rp_work = 0.0
    hold_e_elas = hold_e_frac = hold_e_tot = None

    inc_records = []
    stored_states = {}  # (step, inc) -> dict of arrays

    for idx_state in range(12):
        (f_step, f_inc), u_fil_incr, lpf_fil = fil_states[idx_state]
        (c_ev, c_step, c_inc, c_att, c_rb), snap_buf = commits[idx_state]
        assert (f_step, f_inc) == (c_step, c_inc), ((f_step, f_inc), (c_step, c_inc))
        key = (f_step, f_inc)

        dat_row = dat_rp[key]
        odb_fr = odb_frames[key]
        uel_e_row = uel_energy_rows[idx_state]
        uel_u5_row = uel_u5_rows[idx_state]
        assert int(uel_e_row["Step"]) == f_step and int(uel_e_row["Increment"]) == f_inc
        assert int(uel_u5_row["Step"]) == f_step and int(uel_u5_row["Increment"]) == f_inc

        u_total = u_base + u_fil_incr
        d_full = np.zeros(n_all, dtype=np.float64)
        d_full[pidx] = snap_buf["d_comm"]
        lam_full = np.zeros(n_all, dtype=np.float64)
        lam_full[pidx] = snap_buf["lam_comm"]
        lb_uel_full = np.zeros(n_all, dtype=np.float64)
        lb_uel_full[pidx] = snap_buf["lb_comm"]

        # Verify GP history law exact match: h_comm == max(h_prev, psi+(u_total))
        hq_pred, ht_pred = gf._update_h_trial(mod, u_total, hq_prev, ht_prev)
        max_hq_diff = float(np.max(np.abs(snap_buf["hq_comm"] - hq_pred)))
        max_ht_diff = float(np.max(np.abs(snap_buf["ht_comm"] - ht_pred)))
        max_h_law_diff = max(max_hq_diff, max_ht_diff)
        min_dh_comm = float(min(np.min(snap_buf["hq_comm"] - hq_prev), np.min(snap_buf["ht_comm"] - ht_prev)))

        # Verify committed LB matches previous increment damage (at Hold, initial LB; after Hold, d_prev)
        lb_diff_max = float(np.max(np.abs(snap_buf["lb_comm"] - lb_prev_full[pidx])))
        d_comm_minus_lb = snap_buf["d_comm"] - snap_buf["lb_comm"]
        min_dd_from_lb = float(np.min(d_comm_minus_lb))
        max_dd_from_lb = float(np.max(d_comm_minus_lb))

        # Verify assembled residuals & 7-residual audit with full-precision FIL U + UEL committed D/Lam/H
        r_vec, _, ru_vec, rd_vec, phi_vec = gf._assemble_monolithic(
            mod, u_total, d_full, lam_full, lb_uel_full, hq_prev, ht_prev, free, pidx, include_kdu=False
        )
        rf2_recon = sum(float(ru_vec[2 * ix[n] + 1]) for n in nsets["N_UPPER_HOLE"])
        rf_dict = {int(n): (0.0, 0.0) for n in all_nids}
        for n in nsets["N_LOWER_HOLE"]:
            rf_dict[int(n)] = (float(ru_vec[2 * ix[int(n)]]), float(ru_vec[2 * ix[int(n)] + 1]))
        for n in nsets["N_UPPER_HOLE"]:
            rf_dict[int(n)] = (float(ru_vec[2 * ix[int(n)]]), 0.0)
        rf_dict[rp_nid] = (0.0, rf2_recon)

        hnew_dict = {}
        for i, e in enumerate(mod["q_eids"]):
            for g in range(1, 5):
                hnew_dict[(int(e), g)] = float(snap_buf["hq_comm"][i, g - 1])
        for i, e in enumerate(mod["t_eids"]):
            hnew_dict[(int(e), 1)] = float(snap_buf["ht_comm"][i])

        ud = {int(n): u_total[ix[int(n)]].tolist() for n in all_nids}
        dd_dict = {int(n): float(d_full[ix[int(n)]]) for n in phase_nids}
        ld_dict = {int(n): float(lam_full[ix[int(n)]]) for n in phase_nids}
        lb_dict = {int(n): float(lb_uel_full[ix[int(n)]]) for n in phase_nids}
        ub_dict = {int(n): float(val) for n, val in zip(phase_nids, snap_buf["ub_comm"])}
        d_prev_dict = {int(n): float(d_prev_full[ix[int(n)]]) for n in phase_nids}

        res7 = v.sl.audit_full_geometry_case3_increment(
            nodes, quads, tris, nsets, v.pr.PROPS_MAT, ud, rf_dict, dd_dict, ld_dict,
            hnew_dict, lb_dict, ub_dict, d_prev_by_nid=d_prev_dict, pen_c=1.0
        )

        # Cross-check ODB SDV1 (= float32 element mean of nodal d on umatelem offset 2*N_PHYS) vs nodal snapshot mean
        elem_means_nodal = {}
        for dct in (quads, tris):
            for e, c in dct.items():
                elem_means_nodal[int(e)] = sum(float(d_full[ix[n]]) for n in c) / len(c)
        sdv_offset = 2 * len(elem_means_nodal)
        sdv1_by_phys = {}
        for e_u, _, val in odb_fr["SDV1"]:
            phys_e = int(e_u) - sdv_offset
            sdv1_by_phys.setdefault(phys_e, []).append(float(val))
        assert len(sdv1_by_phys) == len(elem_means_nodal)
        sdv1_diffs = [
            abs(elem_means_nodal[phys_e] - (sum(vals) / len(vals)))
            for phys_e, vals in sdv1_by_phys.items()
        ]
        max_sdv1_diff = float(max(sdv1_diffs))

        # Connected crack front
        tip_info = c45._compute_tip(d_full, ix, nodes, quads, tris)
        u2_incr_fil = float(u_fil_incr[ix[rp_nid], 1])
        u2_total_fil = float(u_total[ix[rp_nid], 1])
        u2_upper_max_err = max(abs(float(u_total[ix[n], 1]) - u2_total_fil) for n in nsets["N_UPPER_HOLE"])

        # Energies & Work
        e_elas_audit = float(res7["e_elas_kNmm"])
        e_frac_audit = float(res7["e_frac_kNmm"])
        e_tot_audit = float(res7["e_total_kNmm"])
        e_elas_uel = float(uel_e_row["E_elastic_kNmm"])
        e_frac_uel = float(uel_e_row["E_fracture_kNmm"])
        e_tot_uel = float(uel_e_row["E_total_kNmm"])

        if idx_state == 0:
            hold_e_elas, hold_e_frac, hold_e_tot = e_elas_audit, e_frac_audit, e_tot_audit
            step_rp_work = 0.0
            step_de_tot = 0.0
            cum_de_tot = 0.0
            prev_e_tot = e_tot_audit
        else:
            step_rp_work = 0.5 * (prev_rf2_recon + rf2_recon) * (u2_total_fil - prev_u2_total)
            cum_signed_rp_work += step_rp_work
            step_de_tot = e_tot_audit - prev_e_tot
            cum_de_tot = e_tot_audit - hold_e_tot
            prev_e_tot = e_tot_audit

        av = c45._active_codes(d_full, lam_full, lb_uel_full, pidx)
        counts = c45._active_counts(av)

        # Use full-precision normalized time u2_incr_fil / 0.0005 (avoids 3-sig-fig .dat rounding e.g. 0.888 vs exact 0.8875)
        t_step2 = 0.0 if f_step == 1 else float(u2_incr_fil / 0.0005)
        t_step2_uel = 0.0 if f_step == 1 else float(uel_e_row["StepTime"])
        assert abs(t_step2 - t_step2_uel) <= 1.0e-7, (t_step2, t_step2_uel)
        odb_rf2 = float(odb_fr["RF"][1])
        odb_u2 = float(odb_fr["U"][1])

        rec = {
            "seq": idx_state + 1,
            "step": f_step,
            "inc": f_inc,
            "attempt": c_att,
            "rollback_count": c_rb,
            "t_step2": t_step2,
            "u2_incr_fil_mm": u2_incr_fil,
            "u2_incr_dat_mm": float(dat_row["u2_incr_mm"]),
            "u2_incr_odb_mm": odb_u2,
            "u2_total_mm": u2_total_fil,
            "u2_upper_hole_max_err_mm": float(u2_upper_max_err),
            "rf2_recon_kN": float(rf2_recon),
            "rf2_dat_kN": float(dat_row["rf2_kN"]),
            "rf2_odb_kN": odb_rf2,
            "rf2_recon_minus_odb_abs_kN": float(abs(rf2_recon - odb_rf2)),
            "max_free_mech_res_kN": float(res7["max_free_mech_residual_kN"]),
            "mpc_err_mm": float(res7["mpc_kinematic_err_mm"]),
            "phase_stat_res_kNmm": float(res7["stationarity_inf_kNmm"]),
            "pdas_phi_inf": float(res7["phi_inf_kNmm"]),
            "feasibility_violation": float(res7["feasibility_violation"]),
            "res7_pass": bool(res7["pass"]),
            "max_d": float(np.max(snap_buf["d_comm"])),
            "min_d": float(np.min(snap_buf["d_comm"])),
            "max_d_inc_from_lb": max_dd_from_lb,
            "min_d_inc_from_lb": min_dd_from_lb,
            "lb_vs_prev_comm_max_diff": lb_diff_max,
            "max_gp_history_law_diff": max_h_law_diff,
            "min_gp_history_inc": min_dh_comm,
            "gp_activated_count": int(
                np.sum(snap_buf["hq_comm"] > hq_prev) + np.sum(snap_buf["ht_comm"] > ht_prev)
            ),
            "max_sdv1_odb_vs_nodal_diff": max_sdv1_diff,
            "e_elas_audit_kNmm": e_elas_audit,
            "e_frac_audit_kNmm": e_frac_audit,
            "e_total_audit_kNmm": e_tot_audit,
            "e_elas_uel_kNmm": e_elas_uel,
            "e_frac_uel_kNmm": e_frac_uel,
            "e_total_uel_kNmm": e_tot_uel,
            "e_tot_audit_minus_uel_kNmm": float(abs(e_tot_audit - e_tot_uel)),
            "step_signed_rp_work_kNmm": float(step_rp_work),
            "step_de_total_kNmm": float(step_de_tot),
            "step_energy_defect_kNmm": float(step_rp_work - step_de_tot),
            "cum_signed_rp_work_kNmm": float(cum_signed_rp_work),
            "cum_de_total_kNmm": float(cum_de_tot),
            "cum_energy_defect_kNmm": float(cum_signed_rp_work - cum_de_tot),
            "cum_energy_defect_mJ": float(1000.0 * (cum_signed_rp_work - cum_de_tot)),
            "cum_energy_defect_pct_of_de_tot": float(
                100.0 * (cum_signed_rp_work - cum_de_tot) / cum_de_tot
            ) if cum_de_tot != 0.0 else 0.0,
            "tip_x_mm": float(tip_info["tip_x_mm"]),
            "tip_y_mm": float(tip_info["tip_y_mm"]),
            "connected_broken_elems": int(tip_info["connected_elem_count"]),
            "total_broken_elems": int(sum(1 for val in elem_means_nodal.values() if val >= 0.5)),
            "pdas_active_counts": counts,
            "uel_u5_reported_active_lower": int(uel_u5_row["ActiveLower"]),
            "uel_u5_reported_active_free": int(uel_u5_row["FreeCount"]),
            "seven_residual_pass": (
                bool(res7["pass"])
                and float(res7["max_free_mech_residual_kN"]) <= 1.0e-10
                and float(res7["mpc_kinematic_err_mm"]) == 0.0
                and float(res7["stationarity_inf_kNmm"]) <= 1.0e-7
                and float(res7["phi_inf_kNmm"]) <= 1.0e-7
                and min_dd_from_lb >= -1.0e-7
                and min_dh_comm >= -1.0e-14
                and max_h_law_diff <= 1.0e-12
            ),
        }
        inc_records.append(rec)

        stored_states[key] = {
            "u": u_total.copy(),
            "d": d_full.copy(),
            "lam": lam_full.copy(),
            "lb": lb_uel_full.copy(),
            "hq": snap_buf["hq_comm"].copy(),
            "ht": snap_buf["ht_comm"].copy(),
            "rf2": rf2_recon,
            "e_elas": e_elas_audit,
            "e_frac": e_frac_audit,
            "e_tot": e_tot_audit,
            "tip_x": float(tip_info["tip_x_mm"]),
            "rec": rec,
        }

        prev_u2_total = u2_total_fil
        prev_rf2_recon = rf2_recon
        hq_prev = snap_buf["hq_comm"].copy()
        ht_prev = snap_buf["ht_comm"].copy()
        d_prev_full = d_full.copy()
        # Note: after Step-1-Hold, LB becomes committed d_prev for Step-2-Advance!
        lb_prev_full = d_full.copy()

    # 6. Load Offline Reference States (Hold + Substeps 1..5 + SingleStep)
    def load_offline_ref(npz_path, target_u2):
        z = np.load(npz_path)
        if "u_eq" in z.files:
            uu = np.asarray(z["u_eq"], dtype=np.float64)
            dd_sub = np.asarray(z["d_eq"], dtype=np.float64)
            ll_sub = np.asarray(z["lam_eq"], dtype=np.float64)
            dd = np.zeros(n_all, dtype=np.float64)
            dd[pidx] = dd_sub
            ll = np.zeros(n_all, dtype=np.float64)
            ll[pidx] = ll_sub
            return uu, dd, ll, hq_init.copy(), ht_init.copy()
        else:
            if "hq" in z.files and "ht" in z.files:
                hq_out = np.asarray(z["hq"], dtype=np.float64)
                ht_out = np.asarray(z["ht"], dtype=np.float64)
            else:
                h_map = {(int(e), int(k)): float(val) for e, k, val in zip(z["gp_eids"], z["gp_kpts"], z["h"])}
                hq_out = np.array([[h_map[(int(e), g)] for g in range(1, 5)] for e in mod["q_eids"]], dtype=np.float64)
                ht_out = np.array([h_map[(int(e), 1)] for e in mod["t_eids"]], dtype=np.float64)
            return (
                np.asarray(z["u"], dtype=np.float64),
                np.asarray(z["d"], dtype=np.float64),
                np.asarray(z["lam"], dtype=np.float64),
                hq_out,
                ht_out,
            )

    def eval_ref_metrics(u_ref, d_ref, lam_ref, hq_ref, ht_ref):
        # Compute rf2, e_elas, e_frac, e_tot, tip_x using exact same helpers
        # Assemble mechanical ru at converged state (using hq_ref/ht_ref as already committed -> ru exact)
        r_vec, _, ru_vec, _, _ = gf._assemble_monolithic(
            mod, u_ref, d_ref, lam_ref, d_ref, hq_ref, ht_ref, free, pidx, include_kdu=False
        )
        rf2 = sum(float(ru_vec[2 * ix[n] + 1]) for n in nsets["N_UPPER_HOLE"])
        e_elas, e_frac, e_tot = qa.compute_model_energies(nodes, quads, tris, v.pr.PROPS_MAT, u_ref, d_ref, ix) if hasattr(qa, "compute_model_energies") else (None, None, None)
        if e_elas is None:
            ud = {int(n): u_ref[ix[int(n)]].tolist() for n in all_nids}
            rf_dict = {int(n): (0.0, 0.0) for n in all_nids}
            rf_dict[rp_nid] = (0.0, rf2)
            dd_d = {int(n): float(d_ref[ix[int(n)]]) for n in phase_nids}
            ld_d = {int(n): float(lam_ref[ix[int(n)]]) for n in phase_nids}
            hd_d = {}
            for i, e in enumerate(mod["q_eids"]):
                for g in range(1, 5):
                    hd_d[(int(e), g)] = float(hq_ref[i, g - 1])
            for i, e in enumerate(mod["t_eids"]):
                hd_d[(int(e), 1)] = float(ht_ref[i])
            res = v.sl.audit_full_geometry_case3_increment(
                nodes, quads, tris, nsets, v.pr.PROPS_MAT, ud, rf_dict, dd_d, ld_d,
                hd_d, dd_d, {int(n): 1.0 for n in phase_nids}, d_prev_by_nid=dd_d, pen_c=1.0
            )
            e_elas = float(res["e_elas_kNmm"])
            e_frac = float(res["e_frac_kNmm"])
            e_tot = float(res["e_total_kNmm"])
        tip_x = float(c45._compute_tip(d_ref, ix, nodes, quads, tris)["tip_x_mm"])
        return rf2, e_elas, e_frac, e_tot, tip_x

    # Actually let's check H at Hold: in Step-1-Hold Inc 1, H_comm updated max(h_init, psi+(u_hold)), wait - did offline Hold use h_eq or h_init?
    # Let's check against stored Hold state in 1427503:
    ref_specs = [
        ("Hold", 0.0, (1, 1), v.EQ_NPZ_PATH, True),
        ("Substep1", 0.2, (2, 1), PRIOR_EV / "continuity_1427382_step_01.npz", True),
        ("Substep2", 0.4, (2, 2), PRIOR_EV / "continuity_1427382_step_02.npz", True),
        ("Substep3", 0.6, (2, 6), STEP3_EV / "substep3_budget_1427382_candidate.npz", True),
        ("Substep4", 0.8, None, S45_EV / "substep4_1427382_accepted.npz", False),
        ("Substep5_Terminal", 1.0, (2, 11), S45_EV / "substep5_1427382_accepted.npz", True),
    ]

    comparisons = {}
    for name, t_target, abq_key, npz_path, exact_flag in ref_specs:
        u_r, d_r, lam_r, hq_r, ht_r = load_offline_ref(npz_path, None)
        if name == "Hold":
            hq_r, ht_r = gf._update_h_trial(mod, u_r, hq_init, ht_init)
        rf2_r, eel_r, efr_r, etot_r, tip_r = eval_ref_metrics(u_r, d_r, lam_r, hq_r, ht_r)

        if exact_flag:
            st = stored_states[abq_key]
            cmp_dict = compare_state_arrays(
                name, st["u"], st["d"], st["hq"], st["ht"], st["rf2"],
                st["e_elas"], st["e_frac"], st["e_tot"], st["tip_x"],
                u_r, d_r, hq_r, ht_r, rf2_r, eel_r, efr_r, etot_r, tip_r, pidx
            )
            cmp_dict["comparison_type"] = "DIRECT_EXACT_MATCHED_STEP_TIME"
            cmp_dict["abaqus_key"] = list(abq_key)
            cmp_dict["interpolation_is_diagnostic_only"] = False
            comparisons[name] = cmp_dict
        else:
            # Substep 4 (t = 0.8) lies strictly between (2, 9) t=0.775 and (2, 10) t=0.8875
            s_lo = stored_states[(2, 9)]
            s_hi = stored_states[(2, 10)]
            t_lo = s_lo["rec"]["t_step2"]
            t_hi = s_hi["rec"]["t_step2"]
            w = (t_target - t_lo) / (t_hi - t_lo)
            u_interp = (1.0 - w) * s_lo["u"] + w * s_hi["u"]
            d_interp = (1.0 - w) * s_lo["d"] + w * s_hi["d"]
            hq_interp = (1.0 - w) * s_lo["hq"] + w * s_hi["hq"]
            ht_interp = (1.0 - w) * s_lo["ht"] + w * s_hi["ht"]
            rf2_interp = (1.0 - w) * s_lo["rf2"] + w * s_hi["rf2"]
            eel_interp = (1.0 - w) * s_lo["e_elas"] + w * s_hi["e_elas"]
            efr_interp = (1.0 - w) * s_lo["e_frac"] + w * s_hi["e_frac"]
            etot_interp = (1.0 - w) * s_lo["e_tot"] + w * s_hi["e_tot"]
            tip_interp = float(c45._compute_tip(d_interp, ix, nodes, quads, tris)["tip_x_mm"])
            cmp_dict = compare_state_arrays(
                name, u_interp, d_interp, hq_interp, ht_interp, rf2_interp,
                eel_interp, efr_interp, etot_interp, tip_interp,
                u_r, d_r, hq_r, ht_r, rf2_r, eel_r, efr_r, etot_r, tip_r, pidx
            )
            cmp_dict["comparison_type"] = "EXACT_TARGET_ABSENT_DUE_TO_INC3_CUTBACK_DIAGNOSTIC_LINEAR_INTERPOLATION_ONLY"
            cmp_dict["bracket_keys"] = [[2, 9], [2, 10]]
            cmp_dict["bracket_t_step2"] = [t_lo, t_hi]
            cmp_dict["interp_weight"] = float(w)
            cmp_dict["interpolation_is_diagnostic_only"] = True
            cmp_dict["bracket_lo_diff"] = compare_state_arrays(
                "Substep4_vs_Inc9_t0775", s_lo["u"], s_lo["d"], s_lo["hq"], s_lo["ht"], s_lo["rf2"],
                s_lo["e_elas"], s_lo["e_frac"], s_lo["e_tot"], s_lo["tip_x"],
                u_r, d_r, hq_r, ht_r, rf2_r, eel_r, efr_r, etot_r, tip_r, pidx
            )
            cmp_dict["bracket_hi_diff"] = compare_state_arrays(
                "Substep4_vs_Inc10_t08875", s_hi["u"], s_hi["d"], s_hi["hq"], s_hi["ht"], s_hi["rf2"],
                s_hi["e_elas"], s_hi["e_frac"], s_hi["e_tot"], s_hi["tip_x"],
                u_r, d_r, hq_r, ht_r, rf2_r, eel_r, efr_r, etot_r, tip_r, pidx
            )
            comparisons[name] = cmp_dict

    # Also compare terminal Abaqus vs SingleStep damped monolithic candidate
    u_ss, d_ss, lam_ss, hq_ss, ht_ss = load_offline_ref(PRIOR_EV / "damped_monolithic_1427382_candidate.npz", None)
    rf2_ss, eel_ss, efr_ss, etot_ss, tip_ss = eval_ref_metrics(u_ss, d_ss, lam_ss, hq_ss, ht_ss)
    st_term = stored_states[(2, 11)]
    single_step_cmp = compare_state_arrays(
        "Terminal_Abq_vs_SingleStep", st_term["u"], st_term["d"], st_term["hq"], st_term["ht"], st_term["rf2"],
        st_term["e_elas"], st_term["e_frac"], st_term["e_tot"], st_term["tip_x"],
        u_ss, d_ss, hq_ss, ht_ss, rf2_ss, eel_ss, efr_ss, etot_ss, tip_ss, pidx
    )

    # 7. Cumulative no-healing from Hold to Terminal & Core Mesh Resolution Check
    st_hold = stored_states[(1, 1)]
    cum_dd = st_term["d"][pidx] - st_hold["d"][pidx]
    cum_min_dd = float(np.min(cum_dd))
    cum_max_dd = float(np.max(cum_dd))
    cum_tip_adv = float(st_term["tip_x"] - st_hold["tip_x"])

    # 8. Evaluate Predeclared Acceptance Criteria
    hold_cmp = comparisons["Hold"]
    term_cmp = comparisons["Substep5_Terminal"]
    gates = {
        "solver_exit_0": exec_rec["returncode"] == 0,
        "step2_reached_t1": abs(inc_records[-1]["t_step2"] - 1.0) <= 1e-12,
        "zero_abaqus_errors": "0  ERROR MESSAGES" in msg_txt,
        "lop2_12_of_12_committed": len(lop2_rows) == 12 and len(commits) == 12,
        "rollback_integrity_all_pass": len(rollbacks) == 3 and all(r["rollback_integrity_pass"] for r in rollbacks),
        "all_12_seven_residuals_pass": all(r["seven_residual_pass"] for r in inc_records),
        "all_12_free_mech_le_1e10": max(r["max_free_mech_res_kN"] for r in inc_records) <= 1.0e-10,
        "all_12_mpc_eq_0": max(r["mpc_err_mm"] for r in inc_records) == 0.0,
        "all_12_stat_le_1e7": max(r["phase_stat_res_kNmm"] for r in inc_records) <= 1.0e-7,
        "all_12_phi_le_1e7": max(r["pdas_phi_inf"] for r in inc_records) <= 1.0e-7,
        "all_12_no_healing_ge_m1e7": min(r["min_d_inc_from_lb"] for r in inc_records) >= -1.0e-7 and cum_min_dd >= -1.0e-7,
        "all_12_gp_history_monotone": min(r["min_gp_history_inc"] for r in inc_records) >= -1.0e-14 and max(r["max_gp_history_law_diff"] for r in inc_records) <= 1.0e-12,
        "hold_rf2_within_0_1_pct": abs(100.0 * (st_hold["rf2"] - HOLD_RF2_REF) / HOLD_RF2_REF) <= 0.1,
        "hold_etot_within_0_1_pct": abs(100.0 * (st_hold["e_tot"] - HOLD_ETOT_REF) / HOLD_ETOT_REF) <= 0.1,
        "terminal_rf2_within_0_5_pct": abs(100.0 * (st_term["rf2"] - TERM_RF2_REF) / TERM_RF2_REF) <= 0.5,
        "terminal_etot_within_0_5_pct": abs(100.0 * (st_term["e_tot"] - TERM_ETOT_REF) / TERM_ETOT_REF) <= 0.5,
        "terminal_max_d_diff_le_0_02": term_cmp["max_abs_d_diff"] <= 0.02,
        "terminal_tip_diff_le_0_1026": abs(st_term["tip_x"] - TERM_TIP_REF) <= 0.1026,
        "positive_connected_crack_advance": cum_tip_adv > 0.0,
    }
    all_gates_pass = all(gates.values())

    summary = {
        "job_id": "1427503.mmaster02",
        "job_name": "M1_MC_C3_N3_EARLY_R1_DC_QUAL",
        "adapter_contract": "mode1-case3-methodc-incr-u-v1",
        "qualification_status": "ALL_PREDECLARED_GATES_PASS" if all_gates_pass else "GATE_FAILURE_DETECTED",
        "gates": gates,
        "hashes": hashes,
        "pbs_resources": {
            "ncpus": 1,
            "cput": "00:01:32",
            "walltime": "00:04:10",
            "mem_kb": 878976,
            "exec_host": "mnode099/2",
            "exit_status": 0,
            "abaqus_cpu_s": 79.0,
            "abaqus_wall_s": 81.0,
            "guard_wall_s": exec_rec["wall_s"],
            "cutbacks": 1,
            "total_abaqus_equil_iterations": sum(r["equil_iters"] for r in sta_rows),
            "negative_eigenvalue_warnings": 9,
        },
        "global_extrema_across_12_increments": {
            "max_free_mech_res_kN": max(r["max_free_mech_res_kN"] for r in inc_records),
            "max_mpc_err_mm": max(r["mpc_err_mm"] for r in inc_records),
            "max_phase_stat_res_kNmm": max(r["phase_stat_res_kNmm"] for r in inc_records),
            "max_pdas_phi_inf": max(r["pdas_phi_inf"] for r in inc_records),
            "min_step_d_inc_from_lb": min(r["min_d_inc_from_lb"] for r in inc_records),
            "max_gp_history_law_diff": max(r["max_gp_history_law_diff"] for r in inc_records),
            "min_gp_history_inc": min(r["min_gp_history_inc"] for r in inc_records),
            "max_sdv1_odb_vs_nodal_diff": max(r["max_sdv1_odb_vs_nodal_diff"] for r in inc_records),
            "max_rf2_recon_minus_odb_kN": max(r["rf2_recon_minus_odb_abs_kN"] for r in inc_records),
            "max_e_tot_audit_minus_uel_kNmm": max(r["e_tot_audit_minus_uel_kNmm"] for r in inc_records),
            "hold_to_terminal_min_dd": cum_min_dd,
            "hold_to_terminal_max_dd": cum_max_dd,
            "hold_tip_x_mm": st_hold["tip_x"],
            "terminal_tip_x_mm": st_term["tip_x"],
            "hold_to_terminal_connected_tip_advance_mm": cum_tip_adv,
            "hold_to_terminal_cum_signed_rp_work_kNmm": float(inc_records[-1]["cum_signed_rp_work_kNmm"]),
            "hold_to_terminal_cum_de_total_kNmm": float(inc_records[-1]["cum_de_total_kNmm"]),
            "hold_to_terminal_energy_defect_kNmm": float(inc_records[-1]["cum_energy_defect_kNmm"]),
            "hold_to_terminal_energy_defect_mJ": float(inc_records[-1]["cum_energy_defect_mJ"]),
            "hold_to_terminal_energy_defect_pct_of_de_tot": float(inc_records[-1]["cum_energy_defect_pct_of_de_tot"]),
        },
        "rollbacks": rollbacks,
        "increments": inc_records,
        "reference_comparisons": comparisons,
        "single_step_damped_comparison": single_step_cmp,
        "qualifications": {
            "exact_intermediate_match_states": ["Hold (t=0.0)", "Substep1 (t=0.2)", "Substep2 (t=0.4)", "Substep3 (t=0.6)", "Substep5_Terminal (t=1.0)"],
            "absent_exact_state_due_to_inc3_cutback": "Substep4 (t=0.8) lies between accepted Abaqus increments (2,9) at t=0.775 and (2,10) at t=0.8875; linear interpolation at t=0.8 is strictly diagnostic and not treated as an equilibrated state.",
            "energy_consistency_qualification": (
                "Signed RP work minus total stored energy defect (%.6e kNmm = %.6f mJ, %.4f%% of dE_total) "
                "reflects hybrid non-variational phase-field / staggered-Abaqus path discretization across this increment schedule."
                % (
                    float(inc_records[-1]["cum_energy_defect_kNmm"]),
                    float(inc_records[-1]["cum_energy_defect_mJ"]),
                    float(inc_records[-1]["cum_energy_defect_pct_of_de_tot"]),
                )
            ),
            "energy_unit_conversion": "1e-3 kN*mm = 1 mJ (millijoule).",
            "original_769_halo_membership": "MISSING (historical artifact gap preserved).",
            "audit_wall_seconds": time.monotonic() - t0,
        },
    }

    (EV_DIR / "production_1427503_scientific_audit.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )

    csv_cols = [
        "seq", "step", "inc", "attempt", "rollback_count", "t_step2",
        "u2_incr_fil_mm", "u2_total_mm", "rf2_recon_kN", "rf2_dat_kN", "rf2_odb_kN",
        "max_free_mech_res_kN", "mpc_err_mm", "phase_stat_res_kNmm", "pdas_phi_inf",
        "max_d_inc_from_lb", "min_d_inc_from_lb", "max_gp_history_law_diff", "min_gp_history_inc",
        "e_elas_audit_kNmm", "e_frac_audit_kNmm", "e_total_audit_kNmm",
        "cum_signed_rp_work_kNmm", "cum_de_total_kNmm", "cum_energy_defect_mJ",
        "tip_x_mm", "tip_y_mm", "connected_broken_elems", "total_broken_elems",
    ]
    with open(EV_DIR / "production_1427503_trajectory.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=csv_cols)
        w.writeheader()
        for r in inc_records:
            w.writerow({k: r[k] for k in csv_cols})

    # Save compact NPZ of key production states for downstream figures and tests
    np.savez_compressed(
        EV_DIR / "production_1427503_states_compact.npz",
        all_nids=np.array(all_nids, dtype=np.int64),
        phase_nids=np.array(phase_nids, dtype=np.int64),
        u_hold=stored_states[(1, 1)]["u"],
        d_hold=stored_states[(1, 1)]["d"],
        hq_hold=stored_states[(1, 1)]["hq"],
        ht_hold=stored_states[(1, 1)]["ht"],
        u_s1=stored_states[(2, 1)]["u"],
        d_s1=stored_states[(2, 1)]["d"],
        u_s2=stored_states[(2, 2)]["u"],
        d_s2=stored_states[(2, 2)]["d"],
        u_s3=stored_states[(2, 6)]["u"],
        d_s3=stored_states[(2, 6)]["d"],
        u_inc9=stored_states[(2, 9)]["u"],
        d_inc9=stored_states[(2, 9)]["d"],
        u_inc10=stored_states[(2, 10)]["u"],
        d_inc10=stored_states[(2, 10)]["d"],
        u_term=stored_states[(2, 11)]["u"],
        d_term=stored_states[(2, 11)]["d"],
        lam_term=stored_states[(2, 11)]["lam"],
        hq_term=stored_states[(2, 11)]["hq"],
        ht_term=stored_states[(2, 11)]["ht"],
    )

    print("QUALIFICATION_STATUS:", summary["qualification_status"])
    print("GATES:", json.dumps(gates, indent=2))
    print("EXTREMA:", json.dumps(summary["global_extrema_across_12_increments"], indent=2))
    print("TERMINAL_CMP:", json.dumps(term_cmp, indent=2))
    print("HOLD_CMP:", json.dumps(hold_cmp, indent=2))


if __name__ == "__main__":
    main()
