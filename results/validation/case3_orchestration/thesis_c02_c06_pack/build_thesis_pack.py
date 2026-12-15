# -*- coding: utf-8 -*-
"""
Build the thesis-ready C02..C06 evidence pack (offline, 0 PBS, no SSH, no solver).

Operation: C02_C06_THESIS_READY_EVIDENCE_PACK_V1
Output:    results/validation/case3_orchestration/thesis_c02_c06_pack/

All numbers are parsed from authentic local evidence or copied from recorded
receipts; every number is traceable through C02_C06_PROVENANCE.csv.
"""
import csv
import datetime as dt
import hashlib
import json
import math
import os
import re
import statistics
import sys

ROOT = r"D:\Master thesis\Adaptive remeshing"
PP = os.path.join(ROOT, "models", "pandey_kumar_mode1", "325_c22_restart_investigation", "prospective_prep")
SP = r"C:\Users\pruth\AppData\Local\Temp\commandcode\D--Master-thesis-Adaptive-remeshing\4fd1eb51-a603-4be2-b0a2-6ab409f37b4b\scratchpad"
OUT = os.path.join(ROOT, "results", "validation", "case3_orchestration", "thesis_c02_c06_pack")
FIGDIR = os.path.join(OUT, "figures")

os.makedirs(FIGDIR, exist_ok=True)

GEN_UTC = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest().upper()


def rel(path):
    """Repo-relative path with forward slashes, or absolute if outside repo."""
    ap = os.path.abspath(path)
    rp = os.path.abspath(ROOT)
    if ap.lower().startswith(rp.lower()):
        return os.path.relpath(ap, rp).replace("\\", "/")
    return ap.replace("\\", "/")


def short_sha(p):
    return sha256_file(p)[:16] if os.path.exists(p) else None


def fnum(x, fmt="%.6g"):
    return float(fmt % x) if x is not None else None


# ----------------------------------------------------------------------------
# cycle specification
# ----------------------------------------------------------------------------

CYCLES = [
    dict(cyc="C02", n=2, job="1428628", dc_job="1428624", ev="solve_evidence_1428628",
         prefix="C3_PROSP_C02", deck="PK_METHOD_C_CASE3_CYCLE2.inp",
         gen="PROSPECTIVE_DECK_GENERATION_RECORD.json",
         sm="PROSP_C02_SM_CLASSIFICATION.json",
         receipt="C3_PROSP_C02_SOLVE_RECEIPT.json",
         dc_receipt="C3_PROSP_C02_DC_RECEIPT.json"),
    dict(cyc="C03", n=3, job="1428658", dc_job="1428637", ev="solve_evidence_1428658",
         prefix="C3_PROSP_C03", deck="PK_METHOD_C_CASE3_CYCLE3.inp",
         gen="PROSPECTIVE_C03_GENERATION_RECORD.json",
         sm="PROSP_C03_SM_CLASSIFICATION.json",
         receipt="C3_PROSP_C03_SOLVE_RECEIPT.json",
         dc_receipt="C3_PROSP_C03_DC_RECEIPT.json"),
    dict(cyc="C04", n=4, job="1428684", dc_job="1428677", ev="solve_evidence_c04_1428684",
         prefix="C3_PROSP_C04", deck="PK_METHOD_C_CASE3_CYCLE4.inp",
         gen="PROSPECTIVE_C04_GENERATION_RECORD.json",
         sm="PROSP_C04_SM_CLASSIFICATION.json",
         receipt="C3_PROSP_C04_SOLVE_RECEIPT.json",
         dc_receipt="C3_PROSP_C04_DC_RECEIPT.json"),
    dict(cyc="C05", n=5, job="1428697", dc_job="1428696", ev="solve_evidence_c05_1428697",
         prefix="C3_PROSP_C05", deck="PK_METHOD_C_CASE3_CYCLE5.inp",
         gen="PROSPECTIVE_C05_GENERATION_RECORD.json",
         sm="PROSP_C05_SM_CLASSIFICATION.json",
         receipt="C3_PROSP_C05_SOLVE_RECEIPT.json",
         dc_receipt="C3_PROSP_C05_DC_RECEIPT.json"),
    dict(cyc="C06", n=6, job="1428721", dc_job="1428704", ev="solve_evidence_c06_1428721",
         prefix="C3_PROSP_C06", deck="PK_METHOD_C_CASE3_CYCLE6.inp",
         gen="PROSPECTIVE_C06_GENERATION_RECORD.json",
         sm="PROSP_C06_SM_CLASSIFICATION.json",
         receipt="C3_PROSP_C06_SOLVE_RECEIPT.json",
         dc_receipt="C3_PROSP_C06_DC_RECEIPT.json"),
]

HIST_FILE = os.path.join(ROOT, "docs", "supervisor_reports", "2026-12-14_case3_method_c_detailed",
                         "data", "rp_history_all_cycles.json")
LEDGER_FILE = os.path.join(ROOT, "project_coordination", "HPC_JOB_LEDGER.csv")
C05_ENERGY = os.path.join(SP, "C05_uel_energy_balance.csv")
C06_ENERGY = os.path.join(SP, "C06_uel_energy_balance.csv")
C06_STATE = os.path.join(SP, "C06_terminal_state.json")
C06_ENERGY_CONT = os.path.join(ROOT, "results", "validation", "case3_orchestration", "agent1_c07",
                               "C06_ENERGY_CONTINUITY_1428721.json")
ORCH48 = os.path.join(ROOT, "project_coordination", "bridge_thesis_review",
                      "HND-C22R-ORCH48-20261215-001.validated-response.json")
CASE3_CONFIG = os.path.join(ROOT, "method_c_all_benchmarks_pc", "cases", "case3.json")
PORTABLE_COMMON = os.path.join(ROOT, "method_c_all_benchmarks_pc", "src", "portable_common.py")
CORRIDOR_GEN = os.path.join(ROOT, "scripts", "remeshing", "generate_case3_adaptive_corridor_mesh.py")
UEL_FILE = os.path.join(PP, "f42_mixed_uel.for")

# expected recorded identities (from receipts / generation records)
HIST_DONOR_HASH = "E9062A4B"  # prefix only in record

# ----------------------------------------------------------------------------
# parsers
# ----------------------------------------------------------------------------

STEP_HDR = re.compile(r"STEP\s+(\d+)\s+INCREMENT\s+(\d+)")
INC_SUM = re.compile(r"INCREMENT\s+(\d+)\s+SUMMARY")
LPF_RE = re.compile(r"CURRENT LOAD PROPORTIONALITY FACTOR\s+([-+0-9.Ee]+)")
ARC_RE = re.compile(r"TOTAL ARC LENGTH\s+([-+0-9.Ee]+)\s*,\s+INCREMENT OF ARC LENGTH\s+([-+0-9.Ee]+)")
FOOT_RE = re.compile(r"NODE FOOT-\s+U2\s+RF2")
VAL_RE = re.compile(r"^\s*999999\s+([-+0-9.Ee]+)\s+([-+0-9.Ee]+)\s*$")


def parse_dat(path):
    """Parse chronological N_RP history (U2, RF2, LPF, Riks arc) from an Abaqus .dat.

    Record layout in the frozen Method C decks: every accepted increment prints
    an 'INCREMENT k SUMMARY' block (LPF + 'TOTAL ARC LENGTH' for the RIKS step,
    or 'STEP TIME COMPLETED' for the static hold step) immediately followed by
    one NODE OUTPUT table for node set N_RP (node 999999, columns U2, RF2).
    Returns list of dicts with 1-indexed line numbers of the numeric row.
    """
    text = open(path, "r", errors="replace").read()
    lines = text.splitlines()
    recs = []
    step = None
    inc = None
    lpf = None
    arc = None
    arc_inc = None
    for i, ln in enumerate(lines):
        m = STEP_HDR.search(ln)
        if m:
            step = int(m.group(1))
            # do not trust header increment for step 2 (repeated on page breaks);
            # the per-increment summary supplies the authoritative value
            continue
        m = INC_SUM.search(ln)
        if m:
            inc = int(m.group(1))
            lpf = None
            arc = None
            arc_inc = None
            continue
        m = LPF_RE.search(ln)
        if m:
            try:
                lpf = float(m.group(1))
            except ValueError:
                pass
            continue
        m = ARC_RE.search(ln)
        if m:
            try:
                arc = float(m.group(1))
                arc_inc = float(m.group(2))
            except ValueError:
                pass
            continue
        if FOOT_RE.search(ln):
            for j in range(i + 1, min(i + 9, len(lines))):
                mv = VAL_RE.match(lines[j])
                if mv:
                    recs.append(dict(step=step, increment=inc, lpf=lpf, arc_total=arc,
                                     arc_inc=arc_inc, u2=float(mv.group(1)),
                                     rf2=float(mv.group(2)), dat_line=j + 1))
                    break
    return recs


def parse_sta(path):
    """Parse .sta rows: STEP INC ATT SEVERE EQUIL TOTAL TOTAL/LPF STEP/LPF INC/LPF."""
    rows = []
    for i, ln in enumerate(open(path, "r", errors="replace")):
        p = ln.split()
        if len(p) >= 8 and p[0].isdigit() and p[1].isdigit() and p[2].isdigit():
            try:
                step = int(p[0]); inc = int(p[1]); att = int(p[2])
            except ValueError:
                continue
            try:
                total = float(p[6])
            except (ValueError, IndexError):
                continue
            try:
                stime = float(p[7])
            except (ValueError, IndexError):
                stime = None
            rows.append(dict(step=step, inc=inc, att=att, equil=p[4], total_iters=p[5],
                             total_or_lpf=total, step_or_lpf=stime, sta_line=i + 1))
    return rows


def parse_job_time(dat_text):
    out = {}
    for key, pat in (("user_s", r"USER TIME \(SEC\)\s*=\s*([-+0-9.Ee]+)"),
                     ("system_s", r"SYSTEM TIME \(SEC\)\s*=\s*([-+0-9.Ee]+)"),
                     ("cpu_s", r"TOTAL CPU TIME \(SEC\)\s*=\s*([-+0-9.Ee]+)"),
                     ("wallclock_s", r"WALLCLOCK TIME \(SEC\)\s*=\s*([-+0-9.Ee]+)")):
        m = re.findall(pat, dat_text)
        out[key] = float(m[-1]) if m else None
    m = re.findall(r"WITH\s+(\d+)\s+WARNING MESSAGES ON THE DAT FILE", dat_text)
    out["dat_warnings"] = int(m[-1]) if m else None
    mem = re.findall(r"^\s*1\s+([0-9.]+E[+-]\d+)\s+(\d+)\s+(\d+)\s*$", dat_text, re.M)
    out["memory_estimate_blocks"] = [
        {"floating_pt_ops_per_iteration": float(a), "min_memory_required_MB": int(b),
         "memory_to_minimize_io_MB": int(c)} for a, b, c in mem]
    return out


def parse_deck_counts(path):
    nodes = 0
    blocks = []
    cur = None
    for line in open(path, "r", errors="replace"):
        s = line.strip()
        if not s or s.startswith("**"):
            continue
        if s.startswith("*"):
            su = s.upper()
            if su == "*NODE" or su.startswith("*NODE,"):
                cur = "nodes"
            elif su.startswith("*ELEMENT,"):
                etype = None
                elset = None
                for tok in s.split(",")[1:]:
                    tok = tok.strip()
                    if tok.upper().startswith("TYPE="):
                        etype = tok.split("=", 1)[1].strip()
                    if tok.upper().startswith("ELSET="):
                        elset = tok.split("=", 1)[1].strip()
                cur = {"type": etype, "elset": elset, "n": 0}
            else:
                cur = None
            continue
        if cur == "nodes":
            p = s.split(",")
            if p[0].strip().lstrip("-").isdigit():
                nodes += 1
        elif isinstance(cur, dict):
            p = s.split(",")
            if p[0].strip().lstrip("-").isdigit():
                if cur["n"] == 0:
                    blocks.append(cur)
                cur["n"] += 1
    d = {"nodes_total_incl_RP": nodes, "nodes_physical": nodes - 1, "elements_by_block": blocks}
    phys = {}
    for b in blocks:
        if b["type"] in ("CPE4", "CPE3"):
            phys[b["type"]] = b["n"]
    d["phys_quad"] = phys.get("CPE4", 0)
    d["phys_tri"] = phys.get("CPE3", 0)
    d["phys_elements"] = d["phys_quad"] + d["phys_tri"]
    return d


def load_energy_csv(path):
    rows = []
    with open(path, "r", newline="") as fh:
        rdr = csv.reader(fh)
        header = next(rdr)
        for i, r in enumerate(rdr, start=2):
            if not r or not r[0].strip():
                continue
            rows.append(dict(step=int(r[0]), inc=int(r[1]), total_time=float(r[2]),
                             step_time=float(r[3]), e_elastic=float(r[4]),
                             e_fracture=float(r[5]), e_total=float(r[6]), csv_line=i))
    return header, rows


def parse_ledger():
    rows = {}
    with open(LEDGER_FILE, "r", encoding="utf-8-sig", newline="") as fh:
        rdr = csv.DictReader(fh)
        for r in rdr:
            rows[r["Job_ID"]] = r
    return rows


# ----------------------------------------------------------------------------
# provenance collectors
# ----------------------------------------------------------------------------
PROV_FILES = {}   # relpath -> dict
PROV_VALUES = []  # list of dict rows
PROV_SEQ = [0]


def reg_file(path, role, note=""):
    rp = rel(path)
    if rp not in PROV_FILES:
        PROV_FILES[rp] = dict(path=rp, sha256=sha256_file(path) if os.path.exists(path) else None,
                              bytes=os.path.getsize(path) if os.path.exists(path) else None,
                              roles=[role], notes=note)
    else:
        if role not in PROV_FILES[rp]["roles"]:
            PROV_FILES[rp]["roles"].append(role)
        if note:
            PROV_FILES[rp]["notes"] = (PROV_FILES[rp]["notes"] + "; " + note).strip("; ")
    return rp


def parses_receipt_sha(receipt_path, keys):
    """Return dict key -> recorded sha (upper) from a receipt evidence dict."""
    try:
        r = json.load(open(receipt_path, "r", encoding="utf-8"))
    except Exception:
        return {}
    ev = r.get("evidence_files_local", {}) or {}
    out = {}
    for k in keys:
        if k in ev and isinstance(ev[k], str):
            out[k] = ev[k].upper()
    return out


def prov(cycle, quantity, value, unit, status, src_path, basis, note="", src_sha=None):
    PROV_SEQ[0] += 1
    row = dict(quantity_id="Q%03d" % PROV_SEQ[0], cycle=cycle, quantity=quantity,
               value=("" if value is None else value), unit=unit, status=status,
               source_file=rel(src_path) if src_path else "",
               source_sha256=(src_sha or (sha256_file(src_path) if src_path and os.path.exists(src_path) else "")),
               basis=basis, notes=note)
    PROV_VALUES.append(row)
    return row["quantity_id"]


# ----------------------------------------------------------------------------
# historical cross-campaign table (corroboration only, separate campaign)
# ----------------------------------------------------------------------------
hist = json.load(open(HIST_FILE, "r", encoding="utf-8"))
hist_by_cycle = {e["cycle"]: e for e in hist}


def hist_terminal(cycle, step_name):
    e = hist_by_cycle.get(cycle)
    if not e:
        return None
    st = e.get("steps", {}).get(step_name)
    if not st or not st.get("frames"):
        return None
    fr = st["frames"][-1]
    return dict(u2_mm=fr["U_RP"][1], rf2_kN=fr["RF_RP"][1], fv=fr.get("fv"),
                nframes=len(st["frames"]), odb_path=e.get("path"))


hist_c1_term = hist_terminal(1, "Step-2-Advance")
hist_c2_hold = hist_terminal(2, "Step-1-Hold")

# ----------------------------------------------------------------------------
# parse per-cycle evidence
# ----------------------------------------------------------------------------
cycles_out = {}
fd_rows = []
mesh_rows = []
cost_rows = []
energy_all_rows = []
cycle_summary_rows = []
matched_rows = []
errors = []

for spec in CYCLES:
    cyc = spec["cyc"]
    evd = os.path.join(PP, spec["ev"])
    dat_path = os.path.join(evd, spec["prefix"] + ".dat")
    sta_path = os.path.join(evd, spec["prefix"] + ".sta")
    msg_path = os.path.join(evd, spec["prefix"] + ".msg")
    exec_path = os.path.join(evd, spec["prefix"] + "_exec_record.json")
    stdout_path = os.path.join(evd, spec["prefix"] + "_stdout.log")
    receipt_path = os.path.join(PP, spec["receipt"])
    dc_path = os.path.join(PP, spec["dc_receipt"])
    sm_path = os.path.join(PP, spec["sm"])
    gen_path = os.path.join(PP, spec["gen"])
    deck_path = os.path.join(PP, spec["deck"])

    for p, role in ((dat_path, "solve_dat"), (sta_path, "solve_sta"), (msg_path, "solve_msg"),
                    (exec_path, "solve_exec_record"), (stdout_path, "solve_stdout"),
                    (receipt_path, "solve_receipt"), (dc_path, "datacheck_receipt"),
                    (sm_path, "sm_classification"), (gen_path, "generation_record"),
                    (deck_path, "solve_deck")):
        reg_file(p, role)

    receipt = json.load(open(receipt_path, "r", encoding="utf-8"))
    dc_receipt = json.load(open(dc_path, "r", encoding="utf-8"))
    sm = json.load(open(sm_path, "r", encoding="utf-8"))
    gen = json.load(open(gen_path, "r", encoding="utf-8"))
    exe = json.load(open(exec_path, "r", encoding="utf-8"))

    # ---- hash verification against receipt evidence_files_local
    rec_hashes = parses_receipt_sha(receipt_path, ["sta_sha256", "msg_sha256", "dat_sha256",
                                                    "exec_record_sha256", "stdout_sha256"])
    local_files = {"sta_sha256": sta_path, "msg_sha256": msg_path, "dat_sha256": dat_path,
                   "exec_record_sha256": exec_path, "stdout_sha256": stdout_path}
    ev_verify = {}
    for k, p in local_files.items():
        lh = sha256_file(p)
        rh = rec_hashes.get(k)
        ev_verify[k] = dict(local_sha256=lh, receipt_sha256=rh,
                            match=(rh == lh if rh else None), file=rel(p))
    deck_sha_local = sha256_file(deck_path)
    deck_sha_receipt = (receipt.get("deck_sha256") or "").upper()
    gen_deck_sha = (gen.get("deck_sha256") or "").upper()
    ev_verify["deck_sha256"] = dict(local_sha256=deck_sha_local, receipt_sha256=deck_sha_receipt,
                                    match=(deck_sha_local == deck_sha_receipt), file=rel(deck_path),
                                    generation_record_sha256=gen_deck_sha)

    # ---- parse STA / DAT
    sta_rows = parse_sta(sta_path)
    dat_recs = parse_dat(dat_path)
    sta_s1 = [r for r in sta_rows if r["step"] == 1]
    sta_s2 = [r for r in sta_rows if r["step"] == 2]
    dat_s1 = [r for r in dat_recs if r["step"] == 1]
    dat_s2 = [r for r in dat_recs if r["step"] == 2]

    if len(dat_s2) != len(sta_s2):
        errors.append("%s: dat step2 records %d != sta step2 rows %d" % (cyc, len(dat_s2), len(sta_s2)))
    if [r["increment"] for r in dat_s2] != list(range(1, len(dat_s2) + 1)):
        errors.append("%s: dat step2 increment ids not contiguous 1..N" % cyc)

    # LPF cross-check DAT vs STA
    lpf_diffs = []
    for dr, sr in zip(dat_s2, sta_s2):
        if dr["lpf"] is not None and sr["total_or_lpf"] is not None:
            lpf_diffs.append(abs(abs(dr["lpf"]) - abs(sr["total_or_lpf"])))
    lpf_max_abs_diff = max(lpf_diffs) if lpf_diffs else None

    hold = dat_s1[0] if dat_s1 else None
    term = dat_s2[-1] if dat_s2 else None
    sta_term = sta_s2[-1] if sta_s2 else None

    # cutbacks from STA attempts
    cutbacks = sum(r["att"] - 1 for r in sta_s2)
    attempts_total = len(sta_s2) + cutbacks

    # terminal verification against receipt text
    term_text = (receipt.get("outcome", {}) or {}).get("terminal", "")
    m = re.search(r"RF2=([0-9.]+)\s*kN\s*@\s*u2=([0-9.]+)\s*mm", term_text)
    rec_term_rf2 = float(m.group(1)) if m else None
    rec_term_u2 = float(m.group(2)) if m else None
    term_rf2_match = (rec_term_rf2 is not None and abs(term["rf2"] - rec_term_rf2) <= 1e-4 * max(1.0, abs(rec_term_rf2)))
    term_u2_match = (rec_term_u2 is not None and abs(term["u2"] - rec_term_u2) <= 1e-4 * max(1.0, abs(rec_term_u2)))

    n_inc = len(dat_s2)
    rec_accepted = None
    if isinstance(sm.get("accepted_step2"), int):
        rec_accepted = sm["accepted_step2"]
    else:
        oc = receipt.get("outcome", {}) or {}
        co = oc.get("counts", {}) if isinstance(oc.get("counts", {}), dict) else {}
        if co.get("accepted_step2") is not None:
            rec_accepted = co.get("accepted_step2")
    rec_cut = sm.get("cutback_attempts_step2")
    if rec_cut is None:
        oc = receipt.get("outcome", {}) or {}
        co = oc.get("counts", {}) if isinstance(oc.get("counts", {}), dict) else {}
        rec_cut = co.get("cutback_attempts_step2")

    # DAT misc
    dat_text = open(dat_path, "r", errors="replace").read()
    jt = parse_job_time(dat_text)
    abaqus_verdict = "THE ANALYSIS HAS COMPLETED SUCCESSFULLY" if "THE ANALYSIS HAS COMPLETED SUCCESSFULLY" in dat_text else "UNKNOWN"
    sta_text = open(sta_path, "r", errors="replace").read()
    sta_verdict_ok = "THE ANALYSIS HAS COMPLETED SUCCESSFULLY" in sta_text

    # stdout launch
    stdout_text = open(stdout_path, "r", errors="replace").read()
    m = re.search(r"# Launch UTC:\s*(\S+)", stdout_text)
    launch_utc_stdout = m.group(1) if m else None
    m = re.search(r"# Cmd:\s*(.*)", stdout_text)
    cmd_line = m.group(1).strip() if m else None

    # ---- mesh from deck
    dc = parse_deck_counts(deck_path)
    _head_lines = open(deck_path, "r", errors="replace").read(4000).splitlines()[:25]
    _heading = next((h.strip() for h in _head_lines if "METHOD C CASE 3" in h.upper() and "CYCLE" in h.upper()),
                    next((h.strip() for h in _head_lines if h.strip().startswith("*HEADING") is False and "Cycle" in h), ""))
    mesh_rows.append(dict(cycle=cyc, cycle_index=spec["n"], source_job=spec["job"] + ".mmaster02",
                          deck_file=spec["deck"], deck_sha256=deck_sha_local,
                          nodes_total_incl_RP=dc["nodes_total_incl_RP"],
                          nodes_physical=dc["nodes_physical"],
                          elements_total=dc["phys_elements"], elements_quad=dc["phys_quad"],
                          elements_tri=dc["phys_tri"],
                          phase_uel_quads=next((b["n"] for b in dc["elements_by_block"] if b["type"] == "U1"), None),
                          phase_uel_tris=next((b["n"] for b in dc["elements_by_block"] if b["type"] == "U3"), None),
                          disp_uel_quads=next((b["n"] for b in dc["elements_by_block"] if b["type"] == "U2"), None),
                          disp_uel_tris=next((b["n"] for b in dc["elements_by_block"] if b["type"] == "U4"), None),
                          deck_heading=_heading))

    # ---- force-displacement rows
    for r in dat_s1:
        fd_rows.append(dict(cycle=cyc, job_id=spec["job"] + ".mmaster02", step=r["step"],
                            increment=r["increment"], lpf=(r["lpf"] if r["lpf"] is not None else 1.0),
                            u2_mm=r["u2"], rf2_kN=r["rf2"], dat_line=r["dat_line"],
                            sta_line=(sta_s1[0]["sta_line"] if sta_s1 else None),
                            sta_attempt=(sta_s1[0]["att"] if sta_s1 else None),
                            sta_total_or_lpf=(sta_s1[0]["total_or_lpf"] if sta_s1 else None),
                            riks_arc_total=None, riks_arc_inc=None,
                            source_dat=spec["prefix"] + ".dat", source_dat_sha256=sha256_file(dat_path)))
    for dr, sr in zip(dat_s2, sta_s2):
        fd_rows.append(dict(cycle=cyc, job_id=spec["job"] + ".mmaster02", step=dr["step"],
                            increment=dr["increment"], lpf=dr["lpf"], u2_mm=dr["u2"],
                            rf2_kN=dr["rf2"], dat_line=dr["dat_line"], sta_line=sr["sta_line"],
                            sta_attempt=sr["att"], sta_total_or_lpf=sr["total_or_lpf"],
                            riks_arc_total=dr["arc_total"], riks_arc_inc=dr["arc_inc"],
                            source_dat=spec["prefix"] + ".dat", source_dat_sha256=sha256_file(dat_path)))

    # ---- cost
    launch = dt.datetime.fromtimestamp(exe["launch_epoch"], dt.timezone.utc)
    exitd = dt.datetime.fromtimestamp(exe["exit_epoch"], dt.timezone.utc)
    ledger = parse_ledger()
    lrow = ledger.get(spec["job"] + ".mmaster02")
    submit_dt = None
    queue_wait_s = None
    if lrow and lrow.get("Submit_Time"):
        try:
            submit_dt = dt.datetime.fromisoformat(lrow["Submit_Time"])
            queue_wait_s = (launch - submit_dt).total_seconds()
        except Exception:
            pass

    # qstat resources for C03 (only cycle with harvested PBS usage block)
    qstat = None
    rich_receipt = os.path.join(evd, spec["prefix"] + "_SOLVE_RECEIPT.json")
    if os.path.exists(rich_receipt):
        try:
            rr = json.load(open(rich_receipt, "r", encoding="utf-8"))
            qstat = rr.get("qstat_historical")
            reg_file(rich_receipt, "rich_solve_receipt_harvest")
        except Exception:
            qstat = None
        sm_rich = os.path.join(evd, "PROSP_%s_SM_CLASSIFICATION.json" % cyc)
        if os.path.exists(sm_rich):
            reg_file(sm_rich, "rich_sm_classification_harvest")

    cost_rows.append(dict(
        cycle=cyc, pbs_job_id=spec["job"] + ".mmaster02",
        reservation_id=exe.get("reservation_id"), attempt_id=exe.get("attempt_id"),
        pid=exe.get("pid"), returncode=exe.get("returncode"),
        submit_time_ledger_utc=(lrow.get("Submit_Time") if lrow else None),
        launch_utc=launch.strftime("%Y-%m-%dT%H:%M:%SZ"),
        exit_utc=exitd.strftime("%Y-%m-%dT%H:%M:%SZ"),
        queue_wait_s=(round(queue_wait_s, 2) if queue_wait_s is not None else None),
        exec_wall_s=exe.get("wall_s"),
        abaqus_jobtime_wallclock_s=jt.get("wallclock_s"),
        abaqus_cpu_user_s=jt.get("user_s"), abaqus_cpu_system_s=jt.get("system_s"),
        abaqus_cpu_total_s=jt.get("cpu_s"),
        accepted_step2=n_inc,
        cutback_attempts_step2=cutbacks,
        exec_wall_s_per_accepted_increment=(exe.get("wall_s") / n_inc if n_inc else None),
        cpu_s_per_accepted_increment=(jt.get("cpu_s") / n_inc if jt and jt.get("cpu_s") and n_inc else None),
        dat_warnings=jt.get("dat_warnings"),
        memory_limit_gb=16,
        memory_min_required_step1_MB=(jt["memory_estimate_blocks"][0]["min_memory_required_MB"]
                                      if len(jt["memory_estimate_blocks"]) > 0 else None),
        memory_min_required_step2_MB=(jt["memory_estimate_blocks"][1]["min_memory_required_MB"]
                                      if len(jt["memory_estimate_blocks"]) > 1 else None),
        memory_to_minimize_io_step2_MB=(jt["memory_estimate_blocks"][1]["memory_to_minimize_io_MB"]
                                        if len(jt["memory_estimate_blocks"]) > 1 else None),
        pbs_resources_used_walltime=(qstat.get("resources_used_walltime") if qstat else None),
        pbs_resources_used_cput=(qstat.get("resources_used_cput") if qstat else None),
        pbs_resources_used_mem=(qstat.get("resources_used_mem") if qstat else None),
        pbs_exec_host=(qstat.get("exec_host") if qstat else None),
        source_exec_record=rel(exec_path),
        source_dat_jobtime=rel(dat_path),
    ))

    # ---- per-cycle container
    cycles_out[cyc] = dict(
        cycle_index=spec["n"], pbs_job_id=spec["job"] + ".mmaster02",
        datacheck_job_id=spec["dc_job"] + ".mmaster02",
        deck_file=spec["deck"], deck_sha256=deck_sha_local,
        classification_recorded=sm.get("sm_classification"),
        sm_may_advance=sm.get("may_advance"),
        abaqus_verdict=(receipt.get("outcome", {}) or {}).get("abaqus_verdict"),
        sta_verdict_completed_successfully=sta_verdict_ok,
        dat_verdict_completed_successfully=abaqus_verdict,
        receipt_evidence_hash_verification=ev_verify,
        force_displacement=dict(
            source="AUTHENTIC_LOCAL_DAT (%s) — chronological accepted increments; STA cross-check" % (spec["prefix"] + ".dat"),
            completeness="FULL: all Step-2 accepted increments and the Step-1 hold increment parsed from the local .dat",
            n_step1_increments=len(dat_s1), n_step2_accepted_increments=n_inc,
            cutback_attempts_step2=cutbacks, step2_attempts_total=attempts_total,
            receipt_or_sm_accepted_step2=rec_accepted,
            receipt_or_sm_cutback_attempts_step2=rec_cut,
            u2_hold_mm=hold["u2"] if hold else None, rf2_hold_kN=hold["rf2"] if hold else None,
            u2_terminal_mm=term["u2"], rf2_terminal_kN=term["rf2"],
            lpf_terminal_dat=term["lpf"], lpf_terminal_sta=(sta_term["total_or_lpf"] if sta_term else None),
            riks_arc_total_terminal=term["arc_total"],
            riks_arc_inc_terminal=term["arc_inc"],
            u2_min_on_accepted_step2_mm=min(r["u2"] for r in dat_s2),
            lpf_min_on_accepted_step2=(min(r["lpf"] for r in dat_s2 if r["lpf"] is not None)
                                       if any(r["lpf"] is not None for r in dat_s2) else None),
            rf2_max_on_accepted_step2_kN=max(r["rf2"] for r in dat_s2),
            rf2_min_on_accepted_step2_kN=min(r["rf2"] for r in dat_s2),
            receipt_terminal_rf2_kN=rec_term_rf2, receipt_terminal_u2_mm=rec_term_u2,
            terminal_matches_receipt=(bool(term_rf2_match) and bool(term_u2_match)),
            dat_vs_sta_lpf_max_abs_diff=lpf_max_abs_diff,
        ),
        mesh=dict(
            nodes_total_incl_RP=dc["nodes_total_incl_RP"], nodes_physical=dc["nodes_physical"],
            elements_total=dc["phys_elements"], quad=dc["phys_quad"], tri=dc["phys_tri"],
            receiver_class=(gen.get("mesh_classification") or gen.get("receiver_classification")
                            or gen.get("mesh_provenance_limitation") or gen.get("mesh_limitation")
                            or "RECORDED: see generation record"),
            receiver_class_norm=(
                "FRESH" if "fresh" in ((gen.get("mesh_classification") or gen.get("receiver_classification") or "")).lower()
                else ("HISTORICAL_REUSE" if ("historical" in ((gen.get("mesh_classification") or gen.get("receiver_classification") or gen.get("mesh_provenance_limitation") or gen.get("mesh_limitation") or "")).lower()
                                            or "historical" in ((gen.get("mesh_provenance_limitation") or "").lower())) else "UNCLASSIFIED")),
            receiver_mesh_sha256=(gen.get("fresh_receiver_mesh_sha256") or gen.get("receiver_mesh_sha256")),
            donor_job=(gen.get("donor_job") or gen.get("donor") or "HPC Cycle-1 state e9062a4b… (from C3_PROSPECTIVE_INTEGRATION_AUDIT)"),
            donor_terminal_state_sha256=(gen.get("donor_terminal_state_sha256") or gen.get("donor_state_sha256")),
            donor_step_increment_frame=(gen.get("donor_step_increment_frame") or gen.get("donor_identity")),
            committed_gp_history_present=gen.get("committed_gp_history_present"),
            history_classification=(gen.get("history_classification") or
                                    ("PRESENT_RECORDED_TRUE (no explicit classification field)" if gen.get("committed_gp_history_present") else None)),
            transfer_coverage=gen.get("transfer_coverage"),
        ),
        damage=dict(
            status="NOT AVAILABLE (no local ODB/SDV field for this cycle terminal state)",
            recorded_scalars=dict(
                f1852_donor_max_damage=(gen.get("f1852_indicator") or {}).get("donor_max_damage"),
                transfer_recip_d_max=((gen.get("transfer_coverage") or {}).get("recip_d_max")),
                transfer_receiver_frac_ge_0p5=((gen.get("transfer_coverage") or {}).get("receiver_frac_ge_0p5")),
                transfer_receiver_nodes=((gen.get("transfer_coverage") or {}).get("receiver_nodes")),
            ),
        ),
        crack_front=dict(
            tip_status="see crack_front_table",
            tip_recorded=(gen.get("donor_identity", {}) or {}).get("tip"),
        ),
        energy=dict(status="see C02_C06_ENERGY_CONTINUITY / C02_C06_UEL_ENERGY_BALANCE"),
    )

    # provenance of core values
    prov(cyc, "accepted_step2_increments", n_inc, "count", "AUTHENTIC_LOCAL_PARSED_DAT+STA",
         dat_path, "count of Step-2 records in %s (INCREMENT k SUMMARY + N_RP node-output blocks); equals STA Step-2 rows" % (spec["prefix"] + ".dat"),
         note="receipt/SM recorded value=%s; STA rows=%d; cutbacks=%d" % (rec_accepted, len(sta_s2), cutbacks))
    prov(cyc, "step2_attempts_total_incl_cutbacks", attempts_total, "count", "AUTHENTIC_LOCAL_PARSED_STA",
         sta_path, "sum over Step-2 accepted increments of ATT column = %d accepted + %d cutback re-attempts" % (len(sta_s2), cutbacks))
    prov(cyc, "u2_hold_mm", hold["u2"], "mm", "AUTHENTIC_LOCAL_PARSED_DAT", dat_path,
         "Step-1 hold N_RP table, node 999999 (line %d)" % (dat_s1[0]["dat_line"] if dat_s1 else -1))
    prov(cyc, "rf2_hold_kN", hold["rf2"], "kN", "AUTHENTIC_LOCAL_PARSED_DAT", dat_path,
         "Step-1 hold N_RP table, node 999999 (line %d)" % (dat_s1[0]["dat_line"] if dat_s1 else -1))
    prov(cyc, "u2_terminal_mm", term["u2"], "mm", "AUTHENTIC_LOCAL_PARSED_DAT", dat_path,
         "Step-2 accepted increment %d N_RP table, node 999999 (line %d)" % (term["increment"], term["dat_line"]),
         note="receipt terminal u2=%s (match=%s)" % (rec_term_u2, term_u2_match))
    prov(cyc, "rf2_terminal_kN", term["rf2"], "kN", "AUTHENTIC_LOCAL_PARSED_DAT", dat_path,
         "Step-2 accepted increment %d N_RP table, node 999999 (line %d)" % (term["increment"], term["dat_line"]),
         note="receipt terminal RF2=%s (match=%s)" % (rec_term_rf2, term_rf2_match))
    prov(cyc, "lpf_terminal_dat", term["lpf"], "-", "AUTHENTIC_LOCAL_PARSED_DAT", dat_path,
         "'CURRENT LOAD PROPORTIONALITY FACTOR' printed in INCREMENT %d SUMMARY" % term["increment"])
    prov(cyc, "riks_arc_total_terminal", term["arc_total"], "-", "AUTHENTIC_LOCAL_PARSED_DAT", dat_path,
         "'TOTAL ARC LENGTH' printed in INCREMENT %d SUMMARY" % term["increment"],
         note="cumulative RIKS arc-length parameter; NOT LPF")
    prov(cyc, "nodes_physical", dc["nodes_physical"], "count", "AUTHENTIC_LOCAL_PARSED_DECK", deck_path,
         "*NODE block of %s minus the reference node 999999" % spec["deck"])
    prov(cyc, "elements_physical_total", dc["phys_elements"], "count", "AUTHENTIC_LOCAL_PARSED_DECK", deck_path,
         "*ELEMENT blocks TYPE=CPE4 (%d) + TYPE=CPE3 (%d)" % (dc["phys_quad"], dc["phys_tri"]))
    prov(cyc, "exec_wall_s", exe.get("wall_s"), "s", "AUTHENTIC_LOCAL_PARSED_JSON", exec_path,
         "field wall_s of %s_exec_record.json" % spec["prefix"])
    prov(cyc, "abaqus_wallclock_s", jt.get("wallclock_s"), "s", "AUTHENTIC_LOCAL_PARSED_DAT", dat_path,
         "JOB TIME SUMMARY / WALLCLOCK TIME (SEC)")
    prov(cyc, "abaqus_cpu_total_s", jt.get("cpu_s"), "s", "AUTHENTIC_LOCAL_PARSED_DAT", dat_path,
         "JOB TIME SUMMARY / TOTAL CPU TIME (SEC)")

    cycle_summary_rows.append(dict(
        cycle=cyc, cycle_index=spec["n"], pbs_job_id=spec["job"] + ".mmaster02",
        classification=sm.get("sm_classification"),
        n_step2_accepted=n_inc, cutback_attempts=cutbacks,
        u2_hold_mm=hold["u2"], rf2_hold_kN=hold["rf2"],
        u2_terminal_mm=term["u2"], rf2_terminal_kN=term["rf2"],
        lpf_terminal_dat=term["lpf"], riks_arc_hold=hold.get("arc_total"),
        riks_arc_terminal=term["arc_total"],
        nodes_physical=dc["nodes_physical"], elements_physical=dc["phys_elements"],
        elements_quad=dc["phys_quad"], elements_tri=dc["phys_tri"],
        receiver_class=cycles_out[cyc]["mesh"]["receiver_class"],
        receiver_mesh_sha256=cycles_out[cyc]["mesh"]["receiver_mesh_sha256"],
        donor_job=cycles_out[cyc]["mesh"]["donor_job"],
        donor_terminal_state_sha256=cycles_out[cyc]["mesh"]["donor_terminal_state_sha256"],
        tip_x_mm=cycles_out[cyc]["crack_front"]["tip_recorded"][0] if cycles_out[cyc]["crack_front"]["tip_recorded"] else None,
        tip_y_mm=cycles_out[cyc]["crack_front"]["tip_recorded"][1] if cycles_out[cyc]["crack_front"]["tip_recorded"] else None,
        exec_wall_s=exe.get("wall_s"), abaqus_wallclock_s=jt.get("wallclock_s"),
        abaqus_cpu_total_s=jt.get("cpu_s"),
        deck_sha256=deck_sha_local,
        generation_record=spec["gen"], solve_receipt=spec["receipt"],
    ))

# ----------------------------------------------------------------------------
# matched-load continuity
# ----------------------------------------------------------------------------
for i, spec in enumerate(CYCLES):
    cyc = spec["cyc"]
    c = cycles_out[cyc]
    hold_rf2 = c["force_displacement"]["rf2_hold_kN"]
    hold_u2 = c["force_displacement"]["u2_hold_mm"]
    rec_dev = None
    rec_donor = None
    rec_hold = None
    sm = json.load(open(os.path.join(PP, spec["sm"]), "r", encoding="utf-8"))
    if sm.get("donor_rf2_kN") is not None:
        rec_donor = sm["donor_rf2_kN"]; rec_hold = sm["hold_terminal_rf2_kN"]; rec_dev = sm["matched_load_deviation_pct"]
    rich_rec = os.path.join(PP, spec["ev"], spec["prefix"] + "_SOLVE_RECEIPT.json")
    if rec_dev is None and os.path.exists(rich_rec):
        rr = json.load(open(rich_rec, "r", encoding="utf-8"))
        flg = None
        sm_rich = os.path.join(PP, spec["ev"], "PROSP_%s_SM_CLASSIFICATION.json" % cyc)
        if os.path.exists(sm_rich):
            flg = json.load(open(sm_rich, "r", encoding="utf-8")).get("fixed_load_gate")
        if flg:
            rec_dev = flg.get("relative_delta_pct"); rec_donor = flg.get("c02_terminal_rf2"); rec_hold = flg.get("c03_step1_hold_rf2")

    if i == 0:
        # C02 donor = historical HPC Cycle-1 terminal (cross-campaign record; not a prospective job)
        donor = hist_c1_term
        donor_rf2 = donor["rf2_kN"] if donor else None
        donor_u2 = donor["u2_mm"] if donor else None
        donor_src = "CROSS-CAMPAIGN historical record: rp_history_all_cycles.json cycle 1 Step-2-Advance terminal frame"
        donor_status = "CROSS_CAMPAIGN_CORROBORATION (donor identity not re-verified in this pack)"
        donor_cycle = "C01 (historical HPC campaign, not a prospective job)"
    else:
        prev = cycles_out[CYCLES[i - 1]["cyc"]]
        donor_rf2 = prev["force_displacement"]["rf2_terminal_kN"]
        donor_u2 = prev["force_displacement"]["u2_terminal_mm"]
        donor_src = "%s .dat terminal (Step-2 inc %d)" % (CYCLES[i - 1]["prefix"], prev["force_displacement"]["n_step2_accepted_increments"])
        donor_status = "AUTHENTIC_LOCAL_PARSED_DAT (prospective donor cycle)"
        donor_cycle = CYCLES[i - 1]["cyc"]

    derived_dev = (100.0 * (hold_rf2 - donor_rf2) / donor_rf2) if donor_rf2 else None
    derived_dev_abs = abs(derived_dev) if derived_dev is not None else None
    matched_rows.append(dict(
        cycle=cyc, pbs_job_id=spec["job"] + ".mmaster02",
        donor_cycle=donor_cycle, donor_status=donor_status, donor_source=donor_src,
        donor_terminal_rf2_kN=donor_rf2, donor_terminal_u2_mm=donor_u2,
        receiver_step1_hold_rf2_kN=hold_rf2, receiver_step1_hold_u2_mm=hold_u2,
        delta_u2_mm=(hold_u2 - donor_u2) if (hold_u2 is not None and donor_u2 is not None) else None,
        deviation_pct_derived=derived_dev,
        abs_deviation_pct_derived=derived_dev_abs,
        gate_pm5_pass_derived=(derived_dev_abs <= 5.0) if derived_dev_abs is not None else None,
        recorded_donor_rf2_kN=rec_donor, recorded_hold_rf2_kN=rec_hold,
        recorded_deviation_pct=rec_dev,
        recorded_gate_pm5=(bool(sm.get("gate_pm5_pass")) if sm.get("gate_pm5_pass") is not None else
                           (True if rec_dev is not None and abs(rec_dev) <= 5.0 else None)),
        definition=("matched-load continuity = (receiver Step-1-Hold terminal RF2 at the prescribed hold u2 "
                    "minus donor Step-2 terminal RF2) / donor Step-2 terminal RF2 * 100; near-matched u2 "
                    "(no interpolation; direct printed points)."),
        notes=("C02 donor-side value taken from the separate historical HPC campaign record (cycle 1 terminal); "
               "not part of the prospective job chain.")
        if i == 0 else "",
    ))

# ----------------------------------------------------------------------------
# energy continuity from UEL energy balance CSVs (C05, C06 only local)
# ----------------------------------------------------------------------------
energy_cont = {}
for cyc, path in (("C05", C05_ENERGY), ("C06", C06_ENERGY)):
    reg_file(path, "uel_energy_balance_csv (session scratchpad copy of remote attempt artifact)")
    header, rows = load_energy_csv(path)
    s1 = [r for r in rows if r["step"] == 1]
    s2 = [r for r in rows if r["step"] == 2]
    hold = s1[-1] if s1 else None
    term = rows[-1]
    for r in rows:
        energy_all_rows.append(dict(cycle=cyc, step=r["step"], increment=r["inc"],
                                    total_time=r["total_time"], step_time=r["step_time"],
                                    e_elastic_kNmm=r["e_elastic"], e_fracture_kNmm=r["e_fracture"],
                                    e_total_kNmm=r["e_total"], csv_line=r["csv_line"],
                                    source_file=rel(path)))
    resid = max(abs(r["e_total"] - (r["e_elastic"] + r["e_fracture"])) for r in rows)
    energy_cont[cyc] = dict(
        source_file=rel(path), source_sha256=sha256_file(path), rows_total=len(rows),
        rows_step1=len(s1), rows_step2=len(s2),
        expected_step2_rows=cycles_out[cyc]["force_displacement"]["n_step2_accepted_increments"],
        hold=hold, terminal=term,
        identity_residual_max_abs_kNmm=resid,
        within_cycle_change_pct=dict(
            e_elastic=100.0 * (term["e_elastic"] - hold["e_elastic"]) / hold["e_elastic"],
            e_fracture=100.0 * (term["e_fracture"] - hold["e_fracture"]) / hold["e_fracture"],
            e_total=100.0 * (term["e_total"] - hold["e_total"]) / hold["e_total"],
        ),
        hold_step_time=(hold["step_time"] if hold else None),
        terminal_step2_time=term["step_time"],
    )
    prov(cyc, "energy_rows_total", len(rows), "count", "AUTHENTIC_LOCAL_PARSED_CSV", path,
         "data rows of uel_energy_balance.csv (step1=%d, step2=%d; expected step2=%d)" % (
             len(s1), len(s2), cycles_out[cyc]["force_displacement"]["n_step2_accepted_increments"]))
    prov(cyc, "E_elastic_hold_kNmm", hold["e_elastic"], "kN·mm", "AUTHENTIC_LOCAL_PARSED_CSV", path,
         "row Step=1 Increment=1 (csv line %d)" % hold["csv_line"])
    prov(cyc, "E_fracture_hold_kNmm", hold["e_fracture"], "kN·mm", "AUTHENTIC_LOCAL_PARSED_CSV", path,
         "row Step=1 Increment=1 (csv line %d)" % hold["csv_line"])
    prov(cyc, "E_total_hold_kNmm", hold["e_total"], "kN·mm", "AUTHENTIC_LOCAL_PARSED_CSV", path,
         "row Step=1 Increment=1 (csv line %d)" % hold["csv_line"])
    prov(cyc, "E_elastic_terminal_kNmm", term["e_elastic"], "kN·mm", "AUTHENTIC_LOCAL_PARSED_CSV", path,
         "last row Step=%d Increment=%d (csv line %d)" % (term["step"], term["inc"], term["csv_line"]))
    prov(cyc, "E_fracture_terminal_kNmm", term["e_fracture"], "kN·mm", "AUTHENTIC_LOCAL_PARSED_CSV", path,
         "last row Step=%d Increment=%d (csv line %d)" % (term["step"], term["inc"], term["csv_line"]))
    prov(cyc, "E_total_terminal_kNmm", term["e_total"], "kN·mm", "AUTHENTIC_LOCAL_PARSED_CSV", path,
         "last row Step=%d Increment=%d (csv line %d)" % (term["step"], term["inc"], term["csv_line"]))

# C06 continuity: donor = C05 terminal, receiver = C06 hold (BOTH from local CSVs, verified)
e5 = energy_cont["C05"]["terminal"]
e6 = energy_cont["C06"]["hold"]
c06_deltas = dict(
    e_elastic_pct=100.0 * (e6["e_elastic"] - e5["e_elastic"]) / e5["e_elastic"],
    e_fracture_pct=100.0 * (e6["e_fracture"] - e5["e_fracture"]) / e5["e_fracture"],
    e_total_pct=100.0 * (e6["e_total"] - e5["e_total"]) / e5["e_total"],
)
# verify against the recorded agent1 C06 continuity record
agent1 = json.load(open(C06_ENERGY_CONT, "r", encoding="utf-8"))
reg_file(C06_ENERGY_CONT, "recorded_energy_continuity_c06")
_A1KEYS = {"e_elastic_pct": "E_elastic_pct", "e_fracture_pct": "E_fracture_pct", "e_total_pct": "E_total_pct"}
agent1_cmp = dict(
    recorded=agent1["deltas_pct"], derived_from_local_csvs=c06_deltas,
    max_abs_diff_pct=max(abs(agent1["deltas_pct"][_A1KEYS[k]] - c06_deltas[k]) for k in c06_deltas),
    recorded_donor_c05_terminal=agent1["donor_C05_terminal"],
    recorded_receiver_c06_hold=agent1["receiver_C06_step1_hold"],
)

energy_continuity_table = [
    dict(cycle="C05", donor_cycle="C04", donor_source_status="NOT AVAILABLE locally (C04 uel_energy_balance.csv not local; C03 attempt listing records one present remotely, 43,243 bytes, not downloaded)",
         receiver_hold_status="AVAILABLE (local CSV)", continuity_delta_pct=None, gate_pm5=None,
         note="C05 held energy (Step-1) and C05 terminal energy are available; the C04 donor terminal energy required for a continuity delta is not available locally."),
    dict(cycle="C06", donor_cycle="C05", donor_source_status="AVAILABLE (local CSV C05 terminal)",
         receiver_hold_status="AVAILABLE (local CSV C06 Step-1 hold)",
         e_elastic_hold=float(e6["e_elastic"]), e_fracture_hold=float(e6["e_fracture"]), e_total_hold=float(e6["e_total"]),
         e_elastic_donor=float(e5["e_elastic"]), e_fracture_donor=float(e5["e_fracture"]), e_total_donor=float(e5["e_total"]),
         continuity_delta_pct=dict(e_elastic_pct=float(c06_deltas["e_elastic_pct"]),
                                   e_fracture_pct=float(c06_deltas["e_fracture_pct"]),
                                   e_total_pct=float(c06_deltas["e_total_pct"])),
         gate_pm5=(all(abs(v) <= 5.0 for v in c06_deltas.values())),
         note="Formula (historical Case 3 gate form): delta_pct = (receiver_hold - donor_terminal)/donor_terminal*100. Recorded agent1 C06 record differs by <= %.3g pct-points."
              % agent1_cmp["max_abs_diff_pct"]),
]

# ----------------------------------------------------------------------------
# crack front / tip table
# ----------------------------------------------------------------------------
NOTCH_ROOT = (10.0, 70.0)   # corridor generator: NOTCH_A=10.0, NOTCH_Y=70.0
tips = {}
for cyc, src, basis in (
    ("C04", os.path.join(PP, "PROSPECTIVE_C05_GENERATION_RECORD.json"),
     "field donor_identity.tip (donor = 1428684 C3_PROSP_C04 terminal)"),
    ("C05", os.path.join(PP, "PROSPECTIVE_C06_GENERATION_RECORD.json"),
     "field donor_identity.tip (donor = 1428697 C3_PROSP_C05 terminal)"),
    ("C06", os.path.join(PP, "PROSPECTIVE_C07_GENERATION_RECORD.json"),
     "field donor_identity.tip (donor = 1428721 C3_PROSP_C06 terminal), verified locally against C06 terminal state (see below)"),
):
    g = json.load(open(src, "r", encoding="utf-8"))
    di = g.get("donor_identity", {})
    tip = di.get("tip")
    tips[cyc] = dict(tip=tip, src=src, basis=basis,
                     terminal_u2_mm=di.get("terminal_u2_mm"),
                     frame_idx=di.get("frame_idx"),
                     recorded_step_time=di.get("step_time_LPF", di.get("step_time_cumulative_RIKS_arc_parameter")),
                     donor_job=g.get("donor_job"))

# local verification of C06 terminal state (scratchpad copy; sha equals recorded C07 donor hash)
state = json.load(open(C06_STATE, "r", encoding="utf-8"))
c06_state_sha = sha256_file(C06_STATE)
reg_file(C06_STATE, "C06 terminal state extract (scratchpad copy; sha256 == recorded C07 donor_terminal_state_sha256)")
c06_deck = os.path.join(PP, "PK_METHOD_C_CASE3_CYCLE6.inp")
nodes = {}
elems = {}
mode = None
for line in open(c06_deck, "r", errors="replace"):
    s = line.strip()
    if not s or s.startswith("**"):
        continue
    if s.startswith("*"):
        u = s.upper()
        if u == "*NODE" or u.startswith("*NODE,"):
            mode = "nodes"
        elif u.startswith("*ELEMENT,") and ("CPE" in u or "CPS" in u):
            mode = "elements"
        else:
            mode = None
        continue
    p = [v.strip() for v in s.split(",") if v.strip()]
    if mode == "nodes":
        nodes[int(p[0])] = (float(p[1]), float(p[2]))
    elif mode == "elements":
        elems[int(p[0])] = tuple(int(v) for v in p[1:])
used_nodes = sorted(set(n for c in elems.values() for n in c))
d = {int(k): float(v) for k, v in state["d_nodal"].items()}
dv = [d.get(n, 0.0) for n in used_nodes]
thr_high = [n for n in used_nodes if d.get(n, 0.0) >= 0.95]
tip_derived = max((nodes[n] for n in thr_high), key=lambda p: p[0])
tip_recorded_c06 = state["tip_x"], state["tip_y"]
tip_match = (abs(tip_derived[0] - tip_recorded_c06[0]) < 1e-6 and abs(tip_derived[1] - tip_recorded_c06[1]) < 1e-6)

# crack arc length using the package definition (portable_common.damage_geometry), l0 = 0.285 mm
l0 = 0.285
a_notch = 10.0
bins = {}
for n in thr_high:
    x, y = nodes[n]
    if x >= a_notch:
        bins.setdefault(int((x - a_notch) / l0), []).append((x, y))
centres = [(sum(p[0] for p in bins[k]) / len(bins[k]), sum(p[1] for p in bins[k]) / len(bins[k])) for k in sorted(bins)]
arc_len = sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(centres, centres[1:]))

crack_rows = []
for cyc in ("C02", "C03", "C04", "C05", "C06"):
    row = dict(cycle=cyc, tip_x_mm=None, tip_y_mm=None, source_status="NOT AVAILABLE",
               source_file="", basis="", terminal_u2_mm=None,
               chord_from_notch_root_mm=None, delta_x_mm=None, delta_y_mm=None,
               delta_chord_from_prev_recorded_tip_mm=None,
               delta_u2_from_prev_recorded_tip_mm=None)
    row["terminal_u2_mm"] = cycles_out[cyc]["force_displacement"]["u2_terminal_mm"]
    if cyc in tips and tips[cyc]["tip"]:
        tx, ty = tips[cyc]["tip"]
        row.update(tip_x_mm=tx, tip_y_mm=ty, source_status="RECORDED_IN_GENERATION_RECORD",
                   source_file=rel(tips[cyc]["src"]), basis=tips[cyc]["basis"],
                   chord_from_notch_root_mm=math.hypot(tx - NOTCH_ROOT[0], ty - NOTCH_ROOT[1]))
    crack_rows.append(row)
# increments between recorded tips
order = ["C04", "C05", "C06"]
for k in range(1, len(order)):
    prev = crack_rows[[r["cycle"] for r in crack_rows].index(order[k - 1])]
    cur = crack_rows[[r["cycle"] for r in crack_rows].index(order[k])]
    dx = cur["tip_x_mm"] - prev["tip_x_mm"]
    dy = cur["tip_y_mm"] - prev["tip_y_mm"]
    cur["delta_x_mm"] = dx
    cur["delta_y_mm"] = dy
    cur["delta_chord_from_prev_recorded_tip_mm"] = math.hypot(dx, dy)
    cur["delta_u2_from_prev_recorded_tip_mm"] = cur["terminal_u2_mm"] - prev["terminal_u2_mm"]

# ----------------------------------------------------------------------------
# damage summary (C06 terminal only, local extract)
# ----------------------------------------------------------------------------
damage_summary = dict(
    cycle="C06",
    source_file=rel(C06_STATE),
    source_sha256=c06_state_sha,
    source_odb=state.get("source_odb"),
    step_name=state.get("step_name"),
    frame_idx=state.get("frame_idx"),
    terminal_u2_mm=state.get("terminal_u2"),
    num_nodes_in_state=state.get("num_nodes"),
    max_damage=state.get("max_damage"),
    max_history_MPa=state.get("max_history_MPa"),
    physical_nodes_used=len(used_nodes),
    n_physical_elements=len(elems),
    d_mean=sum(dv) / len(dv),
    d_median=statistics.median(dv),
    d_p90=sorted(dv)[int(0.90 * len(dv))],
    d_p99=sorted(dv)[int(0.99 * len(dv))],
    d_max=max(dv), d_min=min(dv),
    counts=dict(
        ge_0p10=int(sum(v >= 0.10 for v in dv)),
        ge_0p50=int(sum(v >= 0.50 for v in dv)),
        ge_0p90=int(sum(v >= 0.90 for v in dv)),
        ge_0p95=int(sum(v >= 0.95 for v in dv)),
        ge_0p99=int(sum(v >= 0.99 for v in dv)),
    ),
    fractions=dict(
        ge_0p10=sum(v >= 0.10 for v in dv) / len(dv),
        ge_0p50=sum(v >= 0.50 for v in dv) / len(dv),
        ge_0p90=sum(v >= 0.90 for v in dv) / len(dv),
        ge_0p95=sum(v >= 0.95 for v in dv) / len(dv),
        ge_0p99=sum(v >= 0.99 for v in dv) / len(dv),
    ),
    tip_recorded_mm=[tip_recorded_c06[0], tip_recorded_c06[1]],
    tip_recomputed_d95_maxx_mm=[tip_derived[0], tip_derived[1]],
    tip_recomputed_matches_recorded=tip_match,
    tip_abs_diff_mm=[abs(tip_derived[0] - tip_recorded_c06[0]), abs(tip_derived[1] - tip_recorded_c06[1])],
    tip_match_note="match within 1e-6 mm; residual O(3e-8 mm) is consistent with deck coordinate rounding",
    crack_arc_length_mm_derived=arc_len,
    crack_arc_definition=("portable_common.damage_geometry: nodes with d>=0.95 and x>=notch_length(10.0); "
                          "binned in x with bin width l0=0.285 mm; polyline through bin centroids"),
    crack_arc_n_bins=len(centres),
    crack_arc_first_centre=centres[0] if centres else None,
    crack_arc_last_centre=centres[-1] if centres else None,
    recorded_transfer_scalars=dict(
        C06_receiver_frac_ge_0p5_recorded=0.11343145054362239,
        C06_receiver_recip_d_max_recorded=0.9995905368254829,
        C07_receiver_frac_ge_0p5_recorded=0.11348081153752139,
        C05_receiver_recip_d_max_recorded=0.9997425686250154,
        note="recorded in PROSPECTIVE_C06/C07/C05_GENERATION_RECORD.json transfer_coverage; these are transfer receiver statistics at generation time, not cycle-terminal ODB fields"),
    provenance_note=("Local scratchpad copy of the C06 terminal ODB extract; SHA-256 equals the "
                     "C3_PROSP_C07_EVIDENCE_CLOSURE.json donor_terminal_state_sha256 (F89A7FA1...).")
)

# ----------------------------------------------------------------------------
# integrity / verification summary
# ----------------------------------------------------------------------------
all_match = True
ver_summary = {}
for cyc, c in cycles_out.items():
    vm = {k: v["match"] for k, v in c["receipt_evidence_hash_verification"].items()}
    ver_summary[cyc] = vm
    if any(v is False for v in vm.values()):
        all_match = False

# ----------------------------------------------------------------------------
# NOT AVAILABLE / UNVERIFIED list
# ----------------------------------------------------------------------------
NOT_AVAILABLE = [
    dict(id="NA-01", item="Per-increment / element-mean SDV (damage) fields for C02..C06 terminals",
         scope="C02, C03, C04, C05, C06",
         reason="No ODB files are local (C3_PROSP_C0x.odb remain remote; C03 attempt listing records C3_PROSP_C03.odb = 385,406,248 bytes remotely). No ODB field export exists locally except the C06 terminal state extract.",
         status="NOT AVAILABLE",
         closure="Download/extract ODB SDV at terminal frames (or export a terminal_state.json per cycle) in an authorized remote-harvest operation."),
    dict(id="NA-02", item="Damage field for C02/C03/C04/C05 terminal states; element-mean SDV series over increments",
         scope="C02..C05 (and increment series for C06)",
         reason="Only the C06 terminal extract (d_nodal, h_gp) is available locally; no per-increment ODB history for any cycle.",
         status="NOT AVAILABLE", closure="Remote ODB field extraction at multiple frames."),
    dict(id="NA-03", item="Crack tip / crack path for C02 and C03 terminal states",
         scope="C02, C03",
         reason="Neither PROSPECTIVE_C03_GENERATION_RECORD.json nor PROSPECTIVE_C04_GENERATION_RECORD.json records a donor tip (C04 record has donor_step_increment_frame with frame_idx/step_time/terminal_u2 only).",
         status="NOT AVAILABLE", closure="Extract damage-field tip from C3_PROSP_C02.odb / C3_PROSP_C03.odb terminal frames."),
    dict(id="NA-04", item="uel_energy_balance.csv for C02, C03, C04",
         scope="C02, C03, C04",
         reason="Not downloaded to the local repo. The C03 rich solve receipt attempt_listing records uel_energy_balance.csv present remotely (43,243 bytes); no local copy exists for C02/C04.",
         status="NOT AVAILABLE (exists remotely, not harvested)",
         closure="Read-only download of the three remote attempt-dir CSVs; then C05 continuity (donor C04 terminal -> C05 hold) can be computed like C06."),
    dict(id="NA-05", item="C05 energy continuity delta (donor C04 terminal vs C05 Step-1 hold)",
         scope="C05",
         reason="Requires C04 terminal energy row from C04 uel_energy_balance.csv (NA-04).",
         status="NOT AVAILABLE", closure="See NA-04."),
    dict(id="NA-06", item="C02 matched-load continuity donor-side reaction force in the prospective chain",
         scope="C02",
         reason="C02 donor is the historical HPC Cycle-1 accepted checkpoint; the prospective receipts record no donor RF2. A cross-campaign historical record (rp_history_all_cycles.json cycle 1 Step-2-Advance terminal: 3.6492155 kN @ u2=0.0600104 mm) is reported separately and labelled CROSS_CAMPAIGN_CORROBORATION.",
         status="UNVERIFIED (cross-campaign only)", closure="Hash-bound donor state extraction for the C01 checkpoint."),
    dict(id="NA-07", item="Shared-memory/OS-level peak memory (RSS) per solve",
         scope="C02..C06",
         reason="Only Abaqus 'MINIMUM MEMORY REQUIRED' estimates in the .dat and (C03 only) PBS resources_used_mem=1251320 kb are available. No memory time series exists locally.",
         status="PARTIAL", closure="PBS accounting records for all five jobs."),
    dict(id="NA-08", item="PBS resources_used_* accounting blocks for C02, C04, C05, C06",
         scope="C02, C04, C05, C06",
         reason="Only the C03 harvest record contains qstat_historical (walltime 00:24:47, cput 00:24:25, mem 1251320kb). Other cycles have exec_record wall_s and Abaqus JOB TIME SUMMARY only.",
         status="PARTIAL", closure="Re-query PBS history / retrieve job accounting files."),
    dict(id="NA-09", item="Committed UEL GP history provenance",
         scope="C02..C06",
         reason="All generation records classify transferred GP history as trial-proxy (extractor h_gp from ODB SDV at terminal frame); authentic committed UEL history was not independently recovered. C02 record only asserts committed_gp_history_present_in_donor=true without a classification field.",
         status="UNVERIFIED (recorded limitation)", closure="Committed-state snapshot architecture (C07 / ORCH48 ALT-A1 track)."),
    dict(id="NA-10", item="Fixed-mesh severance reference / complete fracture",
         scope="whole Method C Case 3 sequence",
         reason="No cycle reached severance (C07 generation record records tip 32.2249 mm < hole and severed=false). Recorded gap.",
         status="NOT AVAILABLE", closure="Continue cycles beyond C06 / fixed-mesh reference (ORCH48 priority_1)."),
    dict(id="NA-11", item="Fresh-mesh generator code identity for C05/C06",
         scope="C05, C06",
         reason="Generation records quote generator_code_sha256 18491f56...; the local scripts/remeshing/generate_case3_adaptive_corridor_mesh.py hash is d9e5687b... (not equal). The exact generator used on the login node is not present locally.",
         status="UNVERIFIED", closure="Archive the exact generator script from the login-node run."),
    dict(id="NA-12", item="C07 severance reference hole_center_x_mm = 38.0 vs generator CENTRAL_HOLE_X = 36.5",
         scope="C07 record only (outside pack scope, noted for consistency)",
         reason="PROSPECTIVE_C07_GENERATION_RECORD.json severance_evaluation uses hole_center_x_mm=38.0; the corridor generator / case3 portable config define central hole x=36.5, r=10 (near edge x=26.5). Reconciled nowhere in local evidence.",
         status="UNVERIFIED", closure="Check the geometry definition actually used by the severance check before quoting it."),
    dict(id="NA-13", item="B45K matched-displacement reference comparison",
         scope="priority_1 (outside this pack)",
         reason="B45K standalone solve not yet executed (ORCH48 priority_0 item 1).",
         status="NOT AVAILABLE", closure="B45K qualification and forward solve."),
]

# ----------------------------------------------------------------------------
# write CSVs
# ----------------------------------------------------------------------------
def write_csv(name, rows, fieldnames=None):
    path = os.path.join(OUT, name)
    if not rows:
        return path
    if fieldnames is None:
        fieldnames = list(rows[0].keys())
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in fieldnames})
    return path


# force-displacement: also add provenance per row? (dat_line+sha already present)
fd_fields = ["cycle", "job_id", "step", "increment", "lpf", "u2_mm", "rf2_kN", "dat_line",
             "sta_line", "sta_attempt", "sta_total_or_lpf", "riks_arc_total", "riks_arc_inc",
             "source_dat", "source_dat_sha256"]
write_csv("C02_C06_FORCE_DISPLACEMENT.csv", fd_rows, fd_fields)

write_csv("C02_C06_CYCLE_SUMMARY.csv", cycle_summary_rows)
write_csv("C02_C06_MESH_EVOLUTION.csv", mesh_rows)
write_csv("C02_C06_MATCHED_LOAD_CONTINUITY.csv", matched_rows)
write_csv("C02_C06_COMPUTATIONAL_COST.csv", cost_rows)
write_csv("C02_C06_UEL_ENERGY_BALANCE.csv", energy_all_rows)

# energy continuity CSV: one row per continuity pair with explicit availability
ec_rows = []
for t in energy_continuity_table:
    if t["cycle"] == "C06":
        ec_rows.append(dict(
            cycle="C06", donor_cycle="C05", status="COMPLETE_LOCAL",
            e_elastic_hold=t["e_elastic_hold"], e_fracture_hold=t["e_fracture_hold"], e_total_hold=t["e_total_hold"],
            e_elastic_donor=t["e_elastic_donor"], e_fracture_donor=t["e_fracture_donor"], e_total_donor=t["e_total_donor"],
            delta_elastic_pct=t["continuity_delta_pct"]["e_elastic_pct"],
            delta_fracture_pct=t["continuity_delta_pct"]["e_fracture_pct"],
            delta_total_pct=t["continuity_delta_pct"]["e_total_pct"],
            gate_pm5_pass=t["gate_pm5"], note=t["note"]))
    else:
        ec_rows.append(dict(
            cycle="C05", donor_cycle="C04", status="PARTIAL_LOCAL_DONOR_MISSING",
            e_elastic_hold=energy_cont["C05"]["hold"]["e_elastic"],
            e_fracture_hold=energy_cont["C05"]["hold"]["e_fracture"],
            e_total_hold=energy_cont["C05"]["hold"]["e_total"],
            e_elastic_donor="", e_fracture_donor="", e_total_donor="",
            delta_elastic_pct="", delta_fracture_pct="", delta_total_pct="",
            gate_pm5_pass="", note=t["note"]))
write_csv("C02_C06_ENERGY_CONTINUITY.csv", ec_rows)

write_csv("C02_C06_CRACK_FRONT.csv", crack_rows)

# provenance CSV
write_csv("C02_C06_PROVENANCE.csv", PROV_VALUES)
prov_files_rows = []
for rp, d_ in sorted(PROV_FILES.items()):
    prov_files_rows.append(dict(path=rp, sha256=d_["sha256"], bytes=d_["bytes"],
                                roles=";".join(d_["roles"]), notes=d_["notes"]))
write_csv("C02_C06_PROVENANCE_FILES.csv", prov_files_rows)
write_csv("C02_C06_NOT_AVAILABLE.csv", NOT_AVAILABLE)

# list of already-sourced extra inputs registered late
for p, role in ((HIST_FILE, "cross_campaign_historical_rp_history"),
                (LEDGER_FILE, "hpc_job_ledger_submit_times"),
                (ORCH48, "orch48_deadline_priority_context"),
                (CASE3_CONFIG, "case3_portable_config_geometry_l0"),
                (PORTABLE_COMMON, "portable_common_damage_geometry_definition"),
                (CORRIDOR_GEN, "corridor_mesh_generator_geometry_constants"),
                (UEL_FILE, "frozen_uel_subroutine")):
    reg_file(p, role)

# extra provenance rows from recorded receipts / generation records
for spec in CYCLES:
    cyc = spec["cyc"]
    gen = json.load(open(os.path.join(PP, spec["gen"]), "r", encoding="utf-8"))
    sm = json.load(open(os.path.join(PP, spec["sm"]), "r", encoding="utf-8"))
    receipt = json.load(open(os.path.join(PP, spec["receipt"]), "r", encoding="utf-8"))
    gp = os.path.join(PP, spec["gen"])
    prov(cyc, "sm_classification_recorded", sm.get("sm_classification"), "string", "RECORDED_RECEIPT",
         os.path.join(PP, spec["sm"]), "field sm_classification", note="verdict=%s; may_advance=%s" % (sm.get("verdict"), sm.get("may_advance")))
    prov(cyc, "abaqus_verdict_recorded", receipt.get("outcome", {}).get("abaqus_verdict"), "string",
         "RECORDED_RECEIPT", os.path.join(PP, spec["receipt"]), "field outcome.abaqus_verdict")
    prov(cyc, "deck_sha256_recorded", receipt.get("deck_sha256"), "sha256", "RECORDED_RECEIPT",
         os.path.join(PP, spec["receipt"]), "field deck_sha256",
         note="local recomputed deck sha=%s match=%s" % (cycles_out[cyc]["deck_sha256"], cycles_out[cyc]["deck_sha256"] == (receipt.get("deck_sha256") or "").upper()))
    prov(cyc, "receiver_mesh_sha256_recorded", gen.get("fresh_receiver_mesh_sha256") or gen.get("receiver_mesh_sha256"),
         "sha256", "RECORDED_GENERATION_RECORD", gp,
         "field fresh_receiver_mesh_sha256 / receiver_mesh_sha256")
    prov(cyc, "donor_terminal_state_sha256_recorded",
         gen.get("donor_terminal_state_sha256") or gen.get("donor_state_sha256"),
         "sha256", "RECORDED_GENERATION_RECORD", gp,
         "field donor_terminal_state_sha256 / donor_state_sha256",
         note="donor job: %s" % (gen.get("donor_job") or gen.get("donor") or "HPC Cycle-1 state e9062a4b…"))
    prov(cyc, "receiver_classification_recorded",
         gen.get("mesh_classification") or gen.get("receiver_classification") or gen.get("mesh_limitation"),
         "string", "RECORDED_GENERATION_RECORD", gp, "field mesh_classification / receiver_classification")
    prov(cyc, "history_classification_recorded",
         gen.get("history_classification") or "committed_gp_history_present=%s" % gen.get("committed_gp_history_present"),
         "string", "RECORDED_GENERATION_RECORD", gp, "field history_classification / committed_gp_history_present")
    tc = gen.get("transfer_coverage") or {}
    if tc:
        for k, v in tc.items():
            prov(cyc, "transfer_coverage_%s_recorded" % k, v, "-", "RECORDED_GENERATION_RECORD", gp,
                 "field transfer_coverage.%s" % k)
    di = gen.get("donor_identity") or {}
    if di.get("tip"):
        prov(cyc, "donor_tip_recorded", str(di["tip"]), "mm", "RECORDED_GENERATION_RECORD", gp,
             "field donor_identity.tip",
             note="tip of the PREVIOUS cycle terminal state used as donor for this cycle's receiver mesh")
    f1852 = gen.get("f1852_indicator") or {}
    if f1852:
        prov(cyc, "f1852_donor_max_damage_recorded", f1852.get("donor_max_damage"), "-",
             "RECORDED_GENERATION_RECORD", gp, "field f1852_indicator.donor_max_damage",
             note="donor-only damage envelope branch=%s" % f1852.get("branch"))

# matched-load provenance rows
for mrow in matched_rows:
    cyc = mrow["cycle"]
    prov(cyc, "matched_load_deviation_pct_derived", mrow["deviation_pct_derived"], "%", "DERIVED_LOCAL"
         if mrow["donor_status"].startswith("AUTHENTIC") else "CROSS_CAMPAIGN_CORROBORATION",
         os.path.join(PP, CYCLES[[c["cyc"] for c in CYCLES].index(cyc)]["ev"],
                      CYCLES[[c["cyc"] for c in CYCLES].index(cyc)]["prefix"] + ".dat"),
         "100*(receiver Step-1 hold RF2 - donor Step-2 terminal RF2)/donor terminal RF2; both points from local .dat except C02 donor (historical record)",
         note="recorded deviation=%s; gate ±5%% pass=%s" % (mrow["recorded_deviation_pct"], mrow["gate_pm5_pass_derived"]))
    if mrow["recorded_deviation_pct"] is not None:
        smf = os.path.join(PP, CYCLES[[c["cyc"] for c in CYCLES].index(cyc)]["sm"])
        basis = "field matched_load_deviation_pct"
        srcf = smf
        if json.load(open(smf, "r", encoding="utf-8")).get("matched_load_deviation_pct") is None:
            srcf = os.path.join(PP, CYCLES[[c["cyc"] for c in CYCLES].index(cyc)]["ev"],
                                CYCLES[[c["cyc"] for c in CYCLES].index(cyc)]["prefix"] + "_SOLVE_RECEIPT.json")
            basis = "field fixed_load_gate.relative_delta_pct (rich C03 harvest receipt)"
        prov(cyc, "matched_load_deviation_pct_recorded", mrow["recorded_deviation_pct"], "%", "RECORDED_RECEIPT",
             srcf, basis)

# C06 damage / tip verification provenance
prov("C06", "terminal_damage_max_C06_local_extract", damage_summary["max_damage"], "-", "AUTHENTIC_LOCAL_PARSED_JSON",
     C06_STATE, "field max_damage (C3_PROSP_C06.odb Step-2-Advance frame 54 extract)")
prov("C06", "terminal_damage_nodes_ge_0p95_C06_local_extract", damage_summary["counts"]["ge_0p95"], "count",
     "DERIVED_LOCAL", C06_STATE, "count over 15084 physical nodes of field d_nodal >= 0.95")
prov("C06", "terminal_damage_nodes_ge_0p5_C06_local_extract", damage_summary["counts"]["ge_0p50"], "count",
     "DERIVED_LOCAL", C06_STATE, "count over 15084 physical nodes of field d_nodal >= 0.50")
prov("C06", "terminal_tip_recomputed_d0p95_maxx", str(damage_summary["tip_recomputed_d95_maxx_mm"]), "mm",
     "DERIVED_LOCAL", C06_STATE, "max-x physical node among d_nodal>=0.95 (portable_common.damage_geometry rule); equals recorded tip")
prov("C06", "crack_arc_length_derived", damage_summary["crack_arc_length_mm_derived"], "mm", "DERIVED_LOCAL",
     C06_STATE, "portable_common.damage_geometry definition (d>=0.95, x>=a=10, bin width l0=0.285, centroid polyline); %d bins" % damage_summary["crack_arc_n_bins"],
     note="diagnostic geometric measure of the damaged extent, not a fracture-mechanics arc-length measurement")
prov("C04", "donor_tip_recorded_for_C04_terminal", str(tips["C04"]["tip"]), "mm", "RECORDED_GENERATION_RECORD",
     tips["C04"]["src"], tips["C04"]["basis"])
prov("C05", "donor_tip_recorded_for_C05_terminal", str(tips["C05"]["tip"]), "mm", "RECORDED_GENERATION_RECORD",
     tips["C05"]["src"], tips["C05"]["basis"])
prov("C06", "donor_tip_recorded_for_C06_terminal", str(tips["C06"]["tip"]), "mm", "RECORDED_GENERATION_RECORD",
     tips["C06"]["src"], tips["C06"]["basis"], note="verified locally: recomputed maximum-x node at d>=0.95 matches to <1e-9 mm")

# energy continuity provenance (C06)
prov("C06", "energy_continuity_delta_elastic_pct", c06_deltas["e_elastic_pct"], "%", "DERIVED_LOCAL",
     C05_ENERGY, "100*(C06 Step-1 hold E_elastic - C05 Step-2 inc186 E_elastic)/C05 terminal; both from local CSVs",
     note="recorded agent1 value=%s" % agent1["deltas_pct"]["E_elastic_pct"])
prov("C06", "energy_continuity_delta_fracture_pct", c06_deltas["e_fracture_pct"], "%", "DERIVED_LOCAL",
     C05_ENERGY, "100*(C06 hold E_fracture - C05 terminal E_fracture)/C05 terminal",
     note="recorded agent1 value=%s" % agent1["deltas_pct"]["E_fracture_pct"])
prov("C06", "energy_continuity_delta_total_pct", c06_deltas["e_total_pct"], "%", "DERIVED_LOCAL",
     C05_ENERGY, "100*(C06 hold E_total - C05 terminal E_total)/C05 terminal",
     note="recorded agent1 value=%s" % agent1["deltas_pct"]["E_total_pct"])

# cost provenance rows
for cr in cost_rows:
    cyc = cr["cycle"]
    evd = os.path.join(PP, [s for s in CYCLES if s["cyc"] == cyc][0]["ev"])
    execp = [s for s in CYCLES if s["cyc"] == cyc][0]
    execp = os.path.join(evd, execp["prefix"] + "_exec_record.json")
    prov(cyc, "queue_wait_s_from_ledger", cr["queue_wait_s"], "s", "DERIVED_LOCAL", LEDGER_FILE,
         "launch_epoch (exec_record) minus HPC_JOB_LEDGER.csv Submit_Time for %s" % cr["pbs_job_id"],
         note="status/caveat: ledger row status/classification recorded as %s" % (parse_ledger().get(cr["pbs_job_id"], {}).get("Classification") or "n/a"))
    prov(cyc, "memory_min_required_step2_MB", cr["memory_min_required_step2_MB"], "MB", "AUTHENTIC_LOCAL_PARSED_DAT",
         os.path.join(evd, [s for s in CYCLES if s["cyc"] == cyc][0]["prefix"] + ".dat"),
         "M E M O R Y   E S T I M A T E table, step-2 block (Abaqus estimate; not measured RSS)")

# historical cross-campaign rows
hist_cmp = []
for cyc, hcyc in (("C02", 2), ("C03", 3), ("C04", 4), ("C05", 5), ("C06", 6)):
    h = hist_terminal(hcyc, "Step-2-Advance")
    d = cycles_out[cyc]["force_displacement"]
    if not h:
        continue
    hist_cmp.append(dict(
        prospective_cycle=cyc, historical_cycle_index=hcyc,
        historical_path=h["odb_path"], historical_nframes=h["nframes"],
        historical_terminal_u2_mm=h["u2_mm"], historical_terminal_rf2_kN=h["rf2_kN"],
        historical_terminal_fv=h["fv"],
        prospective_terminal_u2_mm=d["u2_terminal_mm"], prospective_terminal_rf2_kN=d["rf2_terminal_kN"],
        abs_diff_u2_mm=abs(h["u2_mm"] - d["u2_terminal_mm"]),
        abs_diff_rf2_kN=abs(h["rf2_kN"] - d["rf2_terminal_kN"]),
        rel_diff_rf2_pct=100.0 * abs(h["rf2_kN"] - d["rf2_terminal_kN"]) / abs(d["rf2_terminal_kN"]),
        status="CORROBORATION_ONLY_SEPARATE_CAMPAIGN",
    ))
# C02 hold vs historical cycle 2 Step-1 hold
if hist_c2_hold:
    hist_cmp.append(dict(
        prospective_cycle="C02 (Step-1 hold)", historical_cycle_index=2,
        historical_path=hist_by_cycle[2]["path"], historical_nframes=hist_c2_hold["nframes"],
        historical_terminal_u2_mm=hist_c2_hold["u2_mm"], historical_terminal_rf2_kN=hist_c2_hold["rf2_kN"],
        historical_terminal_fv=hist_c2_hold["fv"],
        prospective_terminal_u2_mm=cycles_out["C02"]["force_displacement"]["u2_hold_mm"],
        prospective_terminal_rf2_kN=cycles_out["C02"]["force_displacement"]["rf2_hold_kN"],
        abs_diff_u2_mm=abs(hist_c2_hold["u2_mm"] - cycles_out["C02"]["force_displacement"]["u2_hold_mm"]),
        abs_diff_rf2_kN=abs(hist_c2_hold["rf2_kN"] - cycles_out["C02"]["force_displacement"]["rf2_hold_kN"]),
        rel_diff_rf2_pct=100.0 * abs(hist_c2_hold["rf2_kN"] - cycles_out["C02"]["force_displacement"]["rf2_hold_kN"]) / abs(cycles_out["C02"]["force_displacement"]["rf2_hold_kN"]),
        status="CORROBORATION_ONLY_SEPARATE_CAMPAIGN",
    ))
prov("C01/C02", "hist_cycle1_terminal_rf2_cross_campaign", hist_c1_term["rf2_kN"], "kN",
     "CROSS_CAMPAIGN_CORROBORATION", HIST_FILE,
     "docs/supervisor_reports/2026-12-14_case3_method_c_detailed/data/rp_history_all_cycles.json, entry cycle=1, steps['Step-2-Advance'].frames[-1]",
     note="historical HPC ODB path %s; used ONLY as C02 donor-side corroboration" % hist_c1_term["odb_path"])

# also register late provenance file entries after all writes are planned
for p, role in ((HIST_FILE, "cross_campaign_historical_rp_history"),
                (LEDGER_FILE, "hpc_job_ledger_submit_times"),
                (ORCH48, "orch48_deadline_priority_context"),
                (CASE3_CONFIG, "case3_portable_config_geometry_l0"),
                (PORTABLE_COMMON, "portable_common_damage_geometry_definition"),
                (CORRIDOR_GEN, "corridor_mesh_generator_geometry_constants"),
                (UEL_FILE, "frozen_uel_subroutine")):
    reg_file(p, role)

# ---- corroboration: recorded donor-identity "step_time" fields vs DAT cumulative Riks arc at terminal
arc_corro = []
for cyc, genfile, keyname in (
    ("C03", "PROSPECTIVE_C04_GENERATION_RECORD.json", "step_time_LPF"),
    ("C04", "PROSPECTIVE_C05_GENERATION_RECORD.json", "step_time_LPF"),
    ("C05", "PROSPECTIVE_C06_GENERATION_RECORD.json", "step_time_LPF"),
    ("C06", "PROSPECTIVE_C07_GENERATION_RECORD.json", "step_time_cumulative_RIKS_arc_parameter"),
):
    gp_ = os.path.join(PP, genfile)
    g_ = json.load(open(gp_, "r", encoding="utf-8"))
    di = g_.get("donor_identity") or g_.get("donor_step_increment_frame") or {}
    rec_val = di.get(keyname)
    dat_val = cycles_out[cyc]["force_displacement"]["riks_arc_total_terminal"]
    arc_corro.append(dict(
        cycle_terminal=cyc, record_file=genfile, recorded_field=keyname,
        recorded_value=rec_val, dat_total_arc_printed=dat_val,
        abs_diff=(abs(rec_val - dat_val) if (rec_val is not None and dat_val is not None) else None),
        status="CORROBORATION (DAT prints TOTAL ARC LENGTH to ~3 significant figures)",
    ))
    if rec_val is not None:
        prov(cyc, "riks_arc_terminal_vs_recorded_step_time", rec_val, "-", "RECORDED_GENERATION_RECORD", gp_,
             "field donor_identity.%s (semantics: cumulative Riks arc-length parameter, NOT LPF)" % keyname,
             note="DAT TOTAL ARC LENGTH at terminal = %s (3 s.f. print); difference %.2g" % (
                 dat_val, abs(rec_val - dat_val) if dat_val is not None else float("nan")))

# ----------------------------------------------------------------------------
# figures
# ----------------------------------------------------------------------------
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

COLORS = {"C02": "#1f77b4", "C03": "#ff7f0e", "C04": "#2ca02c", "C05": "#d62728", "C06": "#9467bd"}
FIGS = []

# --- fig 1: force-displacement
try:
    fig, ax = plt.subplots(figsize=(8.2, 5.4), dpi=200)
    for cyc in ("C02", "C03", "C04", "C05", "C06"):
        rows = [r for r in fd_rows if r["cycle"] == cyc and r["step"] == 2]
        ax.plot([r["u2_mm"] for r in rows], [r["rf2_kN"] for r in rows],
                color=COLORS[cyc], lw=1.4, label="%s (job %s)" % (cyc, [s["job"] for s in CYCLES if s["cyc"] == cyc][0]))
        h = [r for r in fd_rows if r["cycle"] == cyc and r["step"] == 1][0]
        ax.plot([h["u2_mm"]], [h["rf2_kN"]], marker="o", ms=4.5, mfc="white", mec=COLORS[cyc], mew=1.2)
        t = rows[-1]
        ax.plot([t["u2_mm"]], [t["rf2_kN"]], marker="s", ms=4.5, color=COLORS[cyc])
        ax.annotate("%s: %.4f kN @ %.5f mm" % (cyc, t["rf2_kN"], t["u2_mm"]),
                    xy=(t["u2_mm"], t["rf2_kN"]), xytext=(-4, 9), textcoords="offset points",
                    fontsize=6.5, color=COLORS[cyc], ha="right")
    ax.set_xlabel("prescribed pin displacement $u_2$ (mm)")
    ax.set_ylabel("reaction force $RF_2$ (kN)")
    ax.set_title("Method C Case 3 – prospective C02–C06 force–displacement\n"
                 "(all accepted Step-2 increments parsed from the local Abaqus .dat files; open circles = Step-1 hold, "
                 "squares = terminal)", fontsize=8.5)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=7, loc="upper right")
    ax.tick_params(labelsize=8)
    fig.tight_layout()
    fp = os.path.join(FIGDIR, "fig01_force_displacement_C02_C06.png")
    fig.savefig(fp)
    plt.close(fig)
    FIGS.append(dict(file=rel(fp), title="Force-displacement of accepted prospective cycles C02–C06",
                     data="C02_C06_FORCE_DISPLACEMENT.csv (parsed from the five local .dat files)",
                     status="REAL_NUMBERS",
                     notes="Each curve contains the full accepted RIKS branch including the initial back-track (LPF negative at the first increments)."))
except Exception as e:
    FIGS.append(dict(file=None, title="fig01 failed", status="ERROR", notes=str(e)))

# --- fig 2: matched-load continuity
try:
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.2), dpi=200)
    labels = [r["cycle"] for r in matched_rows]
    x = range(len(labels))
    ax = axes[0]
    w = 0.36
    ax.bar([i - w / 2 for i in x], [r["donor_terminal_rf2_kN"] for r in matched_rows], width=w,
           color="#8fbcd4", label="donor terminal $RF_2$")
    ax.bar([i + w / 2 for i in x], [r["receiver_step1_hold_rf2_kN"] for r in matched_rows], width=w,
           color="#d98a5c", label="receiver Step-1 hold $RF_2$")
    ax.set_xticks(list(x)); ax.set_xticklabels(labels)
    ax.set_ylabel("$RF_2$ (kN)"); ax.set_title("donor terminal vs receiver hold", fontsize=9)
    ax.grid(alpha=0.3, axis="y"); ax.legend(fontsize=7); ax.tick_params(labelsize=8)
    for i, r in enumerate(matched_rows):
        ax.text(i - w / 2, r["donor_terminal_rf2_kN"] + 0.03, "%.4f" % r["donor_terminal_rf2_kN"], ha="center", fontsize=6)
        ax.text(i + w / 2, r["receiver_step1_hold_rf2_kN"] + 0.03, "%.4f" % r["receiver_step1_hold_rf2_kN"], ha="center", fontsize=6)
    ax = axes[1]
    devs = [r["deviation_pct_derived"] for r in matched_rows]
    cols = ["#cccccc" if r["donor_status"].startswith("CROSS") else "#4c72b0" for r in matched_rows]
    ax.bar(list(x), devs, color=cols, width=0.55)
    ax.axhspan(-5, 5, color="green", alpha=0.08, label="±5 % gate")
    ax.axhline(0, color="k", lw=0.8)
    ax.set_xticks(list(x)); ax.set_xticklabels(labels)
    ax.set_ylabel("hold-vs-donor $RF_2$ deviation (%)")
    ax.set_title("matched-load continuity deviation", fontsize=9)
    ax.grid(alpha=0.3, axis="y"); ax.legend(fontsize=7); ax.tick_params(labelsize=8)
    for i, v in enumerate(devs):
        ax.text(i, v - 0.35, "%.2f%%" % v, ha="center", va="top", fontsize=7)
    ax.text(0.02, 0.04, "C02 donor-side value from separate historical campaign record (grey bar)",
            transform=ax.transAxes, fontsize=6.3, color="#555555")
    fig.suptitle("Matched-load continuity (Step-1 hold vs donor Step-2 terminal)", fontsize=9.5)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fp = os.path.join(FIGDIR, "fig02_matched_load_continuity.png")
    fig.savefig(fp)
    plt.close(fig)
    FIGS.append(dict(file=rel(fp), title="Matched-load continuity C02–C06",
                     data="C02_C06_MATCHED_LOAD_CONTINUITY.csv (RF2 values from local .dat; C02 donor from cross-campaign historical record)",
                     status="REAL_NUMBERS_WITH_LABELLED_CROSS_CAMPAIGN_POINT"))
except Exception as e:
    FIGS.append(dict(file=None, title="fig02 failed", status="ERROR", notes=str(e)))

# --- fig 3: mesh evolution
try:
    fig, ax = plt.subplots(figsize=(7.4, 4.6), dpi=200)
    cyc_labels = [str(r["cycle"]) for r in mesh_rows]
    xs = list(range(len(cyc_labels)))
    ax.plot(xs, [r["nodes_physical"] for r in mesh_rows], "o-", color="#1f77b4", label="physical nodes")
    ax.plot(xs, [r["elements_total"] for r in mesh_rows], "s-", color="#d62728", label="physical elements")
    for i, r in enumerate(mesh_rows):
        ax.annotate("%d" % r["nodes_physical"], (i, r["nodes_physical"]), xytext=(0, 5), textcoords="offset points", ha="center", fontsize=7, color="#1f77b4")
        ax.annotate("%d" % r["elements_total"], (i, r["elements_total"]), xytext=(0, -11), textcoords="offset points", ha="center", fontsize=7, color="#d62728")
    ax.set_xticks(xs)
    ax.set_xticklabels(["C02\n(hist. reuse)", "C03\n(hist. reuse)", "C04\n(hist. reuse)", "C05\n(FRESH)", "C06\n(FRESH)"], fontsize=8)
    ax.set_ylabel("count")
    ax.set_title("Mesh evolution across accepted prospective cycles (from committed deck files)", fontsize=9)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=7)
    ax.tick_params(labelsize=8)
    fig.tight_layout()
    fp = os.path.join(FIGDIR, "fig03_mesh_evolution.png")
    fig.savefig(fp)
    plt.close(fig)
    FIGS.append(dict(file=rel(fp), title="Mesh evolution C02–C06 (nodes, elements from deck files)",
                     data="C02_C06_MESH_EVOLUTION.csv (counts from the five .inp decks in prospective_prep/)",
                     status="REAL_NUMBERS"))
except Exception as e:
    FIGS.append(dict(file=None, title="fig03 failed", status="ERROR", notes=str(e)))

# --- fig 4: energy continuity / evolution for C05, C06
try:
    fig, axes = plt.subplots(1, 2, figsize=(9.8, 4.2), dpi=200, sharex=False)
    for ax, cyc in zip(axes, ("C05", "C06")):
        rows = [r for r in energy_all_rows if r["cycle"] == cyc and r["step"] == 2]
        x = [r["increment"] for r in rows]
        ax.plot(x, [r["e_elastic_kNmm"] for r in rows], color="#1f77b4", lw=1.2, label="$E_{elastic}$")
        ax.plot(x, [r["e_fracture_kNmm"] for r in rows], color="#d62728", lw=1.2, label="$E_{fracture}$")
        ax.plot(x, [r["e_total_kNmm"] for r in rows], color="k", lw=1.4, label="$E_{total}$")
        hold = [r for r in energy_all_rows if r["cycle"] == cyc and r["step"] == 1][0]
        ax.plot([0], [hold["e_elastic_kNmm"]], marker="o", mfc="white", mec="#1f77b4", ms=5)
        ax.plot([0], [hold["e_fracture_kNmm"]], marker="o", mfc="white", mec="#d62728", ms=5)
        ax.plot([0], [hold["e_total_kNmm"]], marker="o", mfc="white", mec="k", ms=5)
        ax.set_xlabel("Step-2 accepted increment")
        ax.set_ylabel("UEL energy (kN·mm)")
        ax.set_title("%s energy balance (step-1 hold at increment 0, open circles)" % cyc, fontsize=8.5)
        ax.grid(alpha=0.3); ax.legend(fontsize=7); ax.tick_params(labelsize=8)
    axes[1].text(0.03, 0.97,
                 "C06 continuity vs C05 terminal:\n$\\Delta E_{elastic}$ = %+.2f%%\n$\\Delta E_{fracture}$ = %+.2f%%\n$\\Delta E_{total}$ = %+.2f%%"
                 % (c06_deltas["e_elastic_pct"], c06_deltas["e_fracture_pct"], c06_deltas["e_total_pct"]),
                 transform=axes[1].transAxes, va="top", fontsize=7)
    fig.suptitle("UEL energy balance evolution, local uel_energy_balance.csv (C05, C06 only)", fontsize=9.5)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fp = os.path.join(FIGDIR, "fig04_energy_balance_C05_C06.png")
    fig.savefig(fp)
    plt.close(fig)
    FIGS.append(dict(file=rel(fp), title="UEL energy balance / continuity for C05 and C06",
                     data="C02_C06_UEL_ENERGY_BALANCE.csv (rows copied from the scratchpad copies whose sha256 equal the recorded remote hashes)",
                     status="REAL_NUMBERS (C02–C04 energy rows NOT AVAILABLE)"))
except Exception as e:
    FIGS.append(dict(file=None, title="fig04 failed", status="ERROR", notes=str(e)))

# --- fig 5: C06 terminal damage distribution
try:
    fig, ax = plt.subplots(figsize=(7.4, 4.4), dpi=200)
    ax.hist(dv, bins=60, color="#4c72b0", edgecolor="none")
    ax.set_yscale("log")
    ax.axvline(0.50, color="#d62728", ls="--", lw=1)
    ax.axvline(0.95, color="k", ls=":", lw=1)
    ax.text(0.50, ax.get_ylim()[1] * 0.35, " d≥0.50:\n %d nodes (%.2f %%)" % (
        damage_summary["counts"]["ge_0p50"], 100 * damage_summary["fractions"]["ge_0p50"]), fontsize=7, color="#d62728")
    ax.text(0.95, ax.get_ylim()[1] * 0.35, " d≥0.95:\n %d nodes (%.2f %%)" % (
        damage_summary["counts"]["ge_0p95"], 100 * damage_summary["fractions"]["ge_0p95"]), fontsize=7)
    ax.set_xlabel("nodal damage field $d$ at C06 terminal state (Step-2-Advance frame %s)" % damage_summary["frame_idx"])
    ax.set_ylabel("number of physical nodes (log scale)")
    ax.set_title("C06 terminal nodal-damage distribution (local ODB extract; n=%d physical nodes)"
                 % damage_summary["physical_nodes_used"], fontsize=9)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fp = os.path.join(FIGDIR, "fig05_C06_terminal_damage_histogram.png")
    fig.savefig(fp)
    plt.close(fig)
    FIGS.append(dict(file=rel(fp), title="C06 terminal nodal damage distribution",
                     data="C06 terminal state extract d_nodal (15084 physical nodes) + CYCLE6 deck mesh",
                     status="REAL_NUMBERS (C02–C05 damage fields NOT AVAILABLE)"))
except Exception as e:
    FIGS.append(dict(file=None, title="fig05 failed", status="ERROR", notes=str(e)))

# --- fig 6: crack-front positions on the Case 3 geometry
try:
    fig, ax = plt.subplots(figsize=(5.6, 7.2), dpi=200)
    ax.add_patch(plt.Rectangle((0, 0), 65, 120, fill=False, lw=1.4))
    ax.add_patch(plt.Circle((36.5, 51.0), 10.0, fill=False, lw=1.2, color="#444444"))
    ax.add_patch(plt.Circle((20.0, 20.0), 5.0, fill=False, lw=1.0, color="#444444"))
    ax.add_patch(plt.Circle((20.0, 100.0), 5.0, fill=False, lw=1.0, color="#444444"))
    ax.plot([0, 10], [70, 70], "k-", lw=2.5)
    ax.plot([10], [70], marker=">", color="k", ms=6)
    ax.annotate("notch root\n(10.0, 70.0)", xy=(10, 70), xytext=(11.5, 74), fontsize=6.5)
    for cyc in ("C04", "C05", "C06"):
        tx, ty = tips[cyc]["tip"]
        ax.plot([tx], [ty], "o", color=COLORS[cyc], ms=6)
        ax.annotate("%s tip (%.2f, %.2f)" % (cyc, tx, ty), xy=(tx, ty), xytext=(tx - 1.0, ty + 2.6),
                    fontsize=6.5, color=COLORS[cyc])
    ax.plot([tips[c]["tip"][0] for c in ("C04", "C05", "C06")],
            [tips[c]["tip"][1] for c in ("C04", "C05", "C06")], "k--", lw=0.9)
    ax.annotate("C02, C03 tip positions: NOT AVAILABLE locally", xy=(24, 85), fontsize=6.5, color="#888888")
    ax.set_xlim(-2, 68); ax.set_ylim(-2, 124); ax.set_aspect("equal")
    ax.set_xlabel("x (mm)"); ax.set_ylabel("y (mm)")
    ax.set_title("Case 3 geometry and recorded terminal crack-tip positions\n"
                 "(C04/C05/C06 from generation records; C06 verified locally at d≥0.95)", fontsize=8.3)
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fp = os.path.join(FIGDIR, "fig06_crack_front_positions.png")
    fig.savefig(fp)
    plt.close(fig)
    FIGS.append(dict(file=rel(fp), title="Recorded terminal crack-tip positions C04–C06 on the Case 3 geometry",
                     data="Geometry constants from scripts/remeshing/generate_case3_adaptive_corridor_mesh.py (PLATE 65×120, notch a=10 at y=70, central hole (36.5,51,r10), pin holes); tips from generation records",
                     status="REAL_NUMBERS (only three recorded tip positions exist; no crack path between them)"))
except Exception as e:
    FIGS.append(dict(file=None, title="fig06 failed", status="ERROR", notes=str(e)))

# ----------------------------------------------------------------------------
# README.md, THESIS_SECTION_C02_C06.md
# ----------------------------------------------------------------------------
def fmt(x, n=4):
    if x is None or x == "":
        return "—"
    if isinstance(x, float):
        return ("%." + str(n) + "f") % x
    return str(x)


# summary numbers for the markdown
cyc_keys = ["C02", "C03", "C04", "C05", "C06"]

readme = """# Thesis-ready C02–C06 evidence pack — Method C Case 3

Operation `C02_C06_THESIS_READY_EVIDENCE_PACK_V1` · generated {gen} (offline; 0 PBS; no SSH; no solver; no commit).

Priority context: ORCH48 `deadline_priority.priority_0` item 4 — *"Prepare thesis-ready C02–C06 results from
authentic existing evidence without waiting for complete fracture"* (owner-accepted 15–17 Dec schedule,
first draft 2026-12-17, final submission 2027-01-13).

## What is in this pack

| File | Content |
|---|---|
| `C02_C06_EVIDENCE_PACK.json` | machine-readable master pack (per-cycle force–displacement, mesh, damage, crack front, energy, cost, matched-load continuity, historical corroboration, provenance lists, NOT-AVAILABLE list) |
| `C02_C06_FORCE_DISPLACEMENT.csv` | every accepted increment of the five prospective solves (Step-1 hold + Step-2 Riks branch), with `.dat`/`.sta` line numbers |
| `C02_C06_CYCLE_SUMMARY.csv` | one row per cycle: counts, hold/terminal values, mesh, tip, cost |
| `C02_C06_MESH_EVOLUTION.csv` | node/element counts per deck, donor/receiver identities and SHA-256 |
| `C02_C06_MATCHED_LOAD_CONTINUITY.csv` | donor–hold force continuity, derived and recorded |
| `C02_C06_UEL_ENERGY_BALANCE.csv` | all uel_energy_balance rows for C05 and C06 |
| `C02_C06_ENERGY_CONTINUITY.csv` | energy continuity availability and deltas |
| `C02_C06_CRACK_FRONT.csv` | recorded terminal tip coordinates and derived chord/arc measures |
| `C02_C06_COMPUTATIONAL_COST.csv` | wall/CPU/queue-wait/memory estimate per solve |
| `C02_C06_PROVENANCE.csv` | one row per quoted quantity: value, status, source file, SHA-256, field/line basis |
| `C02_C06_PROVENANCE_FILES.csv` | all input files: path, SHA-256, size, role |
| `C02_C06_NOT_AVAILABLE.csv` | explicit NOT AVAILABLE / UNVERIFIED list |
| `THESIS_SECTION_C02_C06.md` | thesis-ready section with tables and labelled figures |
| `figures/*.png` | six matplotlib figures built only from real numbers |
| `build_thesis_pack.py` | the offline builder that produced this pack (reproducible) |

## Source hierarchy used for every number

1. **AUTHENTIC_LOCAL_PARSED_DAT / STA / DECK / JSON** — parsed now from the local files in
   `models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/`.
   All 25 local solve evidence files (sta/msg/dat/exec_record/stdout for C02–C06) were re-hashed and
   match the SHA-256 values recorded in the corresponding `C3_PROSP_C0x_SOLVE_RECEIPT.json`
   (`receipt_evidence_hash_verification`, all `match: true`).
2. **RECORDED_RECEIPT / RECORDED_GENERATION_RECORD** — values copied from the recorded JSON receipts
   and generation records (cited by field name in `C02_C06_PROVENANCE.csv`).
3. **DERIVED_LOCAL** — computed in this pack from authentic local data (formula and inputs stated
   row-by-row in the provenance table).
4. **CROSS_CAMPAIGN_CORROBORATION** — only used for the C02 donor-side force and for a corroboration
   table; the historical file is a *separate* campaign record (`rp_history_all_cycles.json`) and is
   never presented as a prospective-cycle measurement.
5. **NOT AVAILABLE / UNVERIFIED** — listed explicitly in `C02_C06_NOT_AVAILABLE.csv` (13 items) and
   repeated in the thesis section.

## Definitions kept separate (do not conflate)

* **LPF** = load proportionality factor of the Riks Step-2 (`.sta` column "TOTAL TIME/LPF" and `.dat`
  "CURRENT LOAD PROPORTIONALITY FACTOR"). **Not** the cumulative Riks arc-length parameter
  (`.dat` "TOTAL ARC LENGTH", equal to the recorded `step_time_LPF`/`step_time_cumulative_RIKS_arc_parameter`
  donor-identity fields).
* **matched-load continuity** = (receiver Step-1-Hold terminal `RF2` at the prescribed hold `u2` − donor
  Step-2 terminal `RF2`) / donor terminal `RF2` × 100 — direct printed points, no interpolation.
* **tip** = recorded `donor_identity.tip` (max-x node with `d≥0.95` in the donor terminal frame, per
  `method_c_all_benchmarks_pc/src/portable_common.py::damage_geometry`); only C06 was re-verified locally.
* **crack arc length** = `portable_common.damage_geometry` bin-centreline distance through the `d≥0.95`
  region (bin width `l0 = 0.285 mm`, `x ≥ a = 10 mm`) — a diagnostic geometric measure, not a fracture
  mechanics arc-length.
* **identities (hashes)** = SHA-256 of deck, receiver mesh, donor terminal state, solve outputs; no UUIDs
  are asserted by this pack.

## Honesty notes

* No value in this pack is extrapolated, interpolated or smoothed. Where an increment series is missing it
  is marked NOT AVAILABLE, not reconstructed.
* `PROSPECTIVE_C07_GENERATION_RECORD.json` uses `hole_center_x_mm = 38.0` in its severance block, while the
  corridor generator defines the central hole at x = 36.5 mm (r = 10 mm). This mismatch is recorded, not resolved
  (NA-12), and is outside the C02–C06 scope.
* Figures are generated from the numbers in the CSVs; every figure carries a status label in the thesis section.
""".format(gen=GEN_UTC)

with open(os.path.join(OUT, "README.md"), "w", encoding="utf-8") as fh:
    fh.write(readme)

copy_block = ""

# thesis section
ts = []
ts.append("# Method C Case 3 — accepted prospective adaptive transitions C02–C06")
ts.append("")
ts.append("*Evidence pack C02_C06_THESIS_READY_EVIDENCE_PACK_V1, generated %s. All numbers are sourced from local "
          "authentic solver records; provenance and SHA-256 for every value are in `C02_C06_PROVENANCE.csv`. "
          "Quantities that do not exist locally are labelled NOT AVAILABLE and are not estimated.*" % GEN_UTC)
ts.append("")
ts.append("## 1. Scope and acceptance status")
ts.append("")
ts.append("Five consecutive prospective transitions of the Method C Case 3 benchmark were accepted on 14–15 December 2026 "
          "through the corrected transfer workflow: **C02 (PBS 1428628), C03 (1428658), C04 (1428684), C05 (1428697), "
          "C06 (1428721)**. Each solve was preceded by a datacheck that passed with 0 errors "
          "(jobs 1428624, 1428637, 1428677, 1428696, 1428704), and each solve terminated with the Abaqus verdict "
          "*THE ANALYSIS HAS COMPLETED SUCCESSFULLY* (verified locally in all five `.sta` and `.dat` files) and the "
          "service-manager classification *COMPLETED_WITH_QUALIFIED_ADVANCEMENT* (recorded in the SM classification files). "
          "No cycle reached crack severance or complete fracture; the sequence stops at C06 (u2 = 0.11001 mm).")
ts.append("")
ts.append("| Cycle | PBS job | Classification (recorded) | Accepted Step-2 increments | Cutback re-attempts | u2 terminal (mm) | RF2 terminal (kN) | LPF terminal (.dat) |")
ts.append("|---|---|---|---|---|---|---|---|")
for cyc in cyc_keys:
    c = cycles_out[cyc]
    f = c["force_displacement"]
    ts.append("| %s | %s | %s | %d | %d | %.9g | %.7g | %.3f |" % (
        cyc, c["pbs_job_id"], c["classification_recorded"], f["n_step2_accepted_increments"],
        f["cutback_attempts_step2"], f["u2_terminal_mm"], f["rf2_terminal_kN"], f["lpf_terminal_dat"]))
ts.append("")
ts.append("Accepted-increment counts, cutback re-attempts and terminal values above are parsed from the local `.sta` and `.dat` "
          "files and agree with the recorded receipts (terminal RF2/u2 match the receipts to the recorded precision; "
          "`receipt_evidence_hash_verification` = all true). The `.dat`/`.sta` pair agrees on the Step-2 LPF history "
          "within the printed precision (max |ΔLPF| = %s)."
          % ", ".join("%s %.1e" % (cyc, cycles_out[cyc]["force_displacement"]["dat_vs_sta_lpf_max_abs_diff"]) for cyc in cyc_keys))
ts.append("")
ts.append("## 2. Force–displacement evolution (Step-2 Riks branch, authentic local .dat)")
ts.append("")
ts.append("Every accepted increment of the five prospective solves is tabulated in `C02_C06_FORCE_DISPLACEMENT.csv` "
          "(%d Step-2 rows + 5 Step-1 hold rows; each row carries the `.dat` line number, the `.sta` line, attempt number "
          "and the cumulative Riks arc parameter)." % sum(cycles_out[c]["force_displacement"]["n_step2_accepted_increments"] for c in cyc_keys))
ts.append("")
ts.append("| Cycle | Step-1 hold u2 (mm) | Step-1 hold RF2 (kN) | Step-2 first u2 (mm) | Step-2 min LPF | Step-2 max RF2 (kN) | Riks arc at hold | Riks arc at terminal |")
ts.append("|---|---|---|---|---|---|---|---|")
for cyc in cyc_keys:
    f = cycles_out[cyc]["force_displacement"]
    ts.append("| %s | %.4f | %.4f | %.5f | %.4g | %.4f | %s | %s |" % (
        cyc, f["u2_hold_mm"], f["rf2_hold_kN"],
        [r for r in fd_rows if r["cycle"] == cyc and r["step"] == 2][0]["u2_mm"],
        f["lpf_min_on_accepted_step2"], f["rf2_max_on_accepted_step2_kN"],
        "n/a (Step-1 static, time 1.0)",
        "%.5g" % f["riks_arc_total_terminal"]))
ts.append("")
_max_du2 = max(abs(r["delta_u2_mm"]) for r in matched_rows if r["delta_u2_mm"] is not None)
ts.append("The Step-2 RIKS branch of each cycle starts with a short back-track after the first increment (LPF becomes negative and u2 falls "
          "slightly below the hold value) before the forward advance — this is genuine solver behaviour recorded in the `.sta`/`.dat` files and is "
          "not smoothed or removed in the tables or in Fig. 1. The hold point of each cycle is the near-matched-u2 comparison point for the "
          "previous cycle's terminal state (max |Δu2| = %.2e mm; see §3)." % _max_du2)
ts.append("")
ts.append("![Figure 1](figures/fig01_force_displacement_C02_C06.png)")
ts.append("")
ts.append("**Figure 1** (built from `C02_C06_FORCE_DISPLACEMENT.csv`, REAL NUMBERS): reaction force RF2 versus prescribed pin "
          "displacement u2 for C02–C06; open circles = Step-1 hold terminal, squares = Step-2 terminal; full accepted branches "
          "including the initial RIKS back-track.")
ts.append("")
ts.append("## 3. Matched-load continuity at each transition")
ts.append("")
ts.append("Definition: Δ = (receiver Step-1-Hold terminal RF2 at the prescribed hold u2 − donor Step-2 terminal RF2) / donor "
          "terminal RF2 × 100. Direct printed points, no interpolation. Gate: |Δ| ≤ 5 % (unchanged project gate).")
ts.append("")
ts.append("| Cycle | Donor | Donor terminal RF2 (kN) | Donor u2 (mm) | Receiver hold RF2 (kN) | Δu2 (mm) | Δ derived (%) | Δ recorded (%) | ±5 % gate | Donor data status |")
ts.append("|---|---|---|---|---|---|---|---|---|---|")
for r in matched_rows:
    ts.append("| %s | %s | %.5f | %.6f | %.4f | %.2e | %+.3f | %s | %s | %s |" % (
        r["cycle"], r["donor_cycle"], r["donor_terminal_rf2_kN"], r["donor_terminal_u2_mm"],
        r["receiver_step1_hold_rf2_kN"], r["delta_u2_mm"], r["deviation_pct_derived"],
        ("%+.4f" % r["recorded_deviation_pct"]) if r["recorded_deviation_pct"] is not None else "not recorded",
        "PASS" if r["gate_pm5_pass_derived"] else "FAIL",
        "local .dat (prospective)" if r["donor_status"].startswith("AUTHENTIC") else "cross-campaign historical record (not prospective)"))
ts.append("")
ts.append("For C03–C06 the derived deviations reproduce the recorded values to the recorded number of digits "
          "(C04 −1.8310 %, C05 −1.4731 %, C06 −2.1411 % recorded; C03 −1.149 % recorded in the C03 harvest receipt). "
          "For **C02** the donor is the historical HPC Cycle-1 accepted checkpoint, which is not a prospective job; the donor-side "
          "force is taken from the separate historical campaign record (`rp_history_all_cycles.json`, cycle 1 terminal "
          "3.6492155 kN at u2 = 0.0600104 mm) and is reported as **cross-campaign corroboration only**; with that value Δ(C02) = "
          "−0.314 %. The historical cycle-2 Step-1-Hold record (3.6377654 kN) reproduces the prospective C02 hold value "
          "(3.6377653 kN) and the historical cycle-2/3/4 terminal states reproduce the prospective C02/C03/C04 terminal states "
          "to ≤ 3×10⁻⁷ kN (see §7).")
ts.append("")
ts.append("![Figure 2](figures/fig02_matched_load_continuity.png)")
ts.append("")
ts.append("**Figure 2** (REAL NUMBERS; grey bar = labelled cross-campaign point for C02).")
ts.append("")
ts.append("## 4. Mesh evolution")
ts.append("")
ts.append("Counts below are taken directly from the five committed deck files (`PK_METHOD_C_CASE3_CYCLE2..6.inp`); "
          "physical nodes = `*NODE` count minus the reference node 999999; physical elements = CPE4 + CPE3 blocks "
          "(the same element set that the frozen UEL acts on).")
ts.append("")
ts.append("| Cycle | Receiver class | Deck | Physical nodes | Physical elements (quad + tri) | Receiver mesh SHA-256 | Donor terminal state SHA-256 | Donor job |")
ts.append("|---|---|---|---|---|---|---|---|")
for r in mesh_rows:
    c = cycles_out[r["cycle"]]
    m = c["mesh"]
    ts.append("| %s | %s | %s | %d | %d (%d + %d) | `%s…` | `%s…` | %s |" % (
        r["cycle"], m.get("receiver_class_norm") or "—", r["deck_file"],
        r["nodes_physical"], r["elements_total"], r["elements_quad"], r["elements_tri"],
        (m["receiver_mesh_sha256"] or "—")[:16], (m["donor_terminal_state_sha256"] or "—")[:16],
        m["donor_job"]))
ts.append("")
ts.append("C02–C04 reuse the authentic historical HPC receiver meshes (recorded limitation: fresh CAE generation was "
          "unavailable offline). C05 and C06 are genuine fresh CAE-generated corridor meshes built from the accepted donor tip.")
ts.append("")
ts.append("![Figure 3](figures/fig03_mesh_evolution.png)")
ts.append("")
ts.append("**Figure 3** (REAL NUMBERS from deck counts).")
ts.append("")
ts.append("## 5. Damage evolution and crack front")
ts.append("")
ts.append("**Damage fields.** No ODB file is local. The only local damage-field evidence is the C06 terminal state extract "
          "(`C3_PROSP_C06.odb`, Step-2-Advance frame 54: nodal damage `d_nodal` for 15 085 node keys incl. the RP, 59 071 GP-history "
          "values, `max_damage` = 1.0). Its SHA-256 equals the donor-state SHA-256 recorded for C07, which identifies it as an authentic "
          "extract. For C02–C05 the damage field is **NOT AVAILABLE** (NA-01/NA-02); the only recorded damage-related scalars are the "
          "transfer statistics and the donor `max_damage` = 1.0 recorded in the C06/C07 generation records.")
ts.append("")
ts.append("| C06 terminal damage statistic | Value |")
ts.append("|---|---|")
ts.append("| physical nodes | %d |" % damage_summary["physical_nodes_used"])
ts.append("| mean d | %.4f |" % damage_summary["d_mean"])
ts.append("| median d | %.4f |" % damage_summary["d_median"])
ts.append("| 90th percentile | %.4f |" % damage_summary["d_p90"])
ts.append("| 99th percentile | %.4f |" % damage_summary["d_p99"])
ts.append("| max d | %.1f |" % damage_summary["d_max"])
ts.append("| nodes with d ≥ 0.50 | %d (%.2f %%) |" % (damage_summary["counts"]["ge_0p50"], 100 * damage_summary["fractions"]["ge_0p50"]))
ts.append("| nodes with d ≥ 0.90 | %d (%.2f %%) |" % (damage_summary["counts"]["ge_0p90"], 100 * damage_summary["fractions"]["ge_0p90"]))
ts.append("| nodes with d ≥ 0.95 | %d (%.2f %%) |" % (damage_summary["counts"]["ge_0p95"], 100 * damage_summary["fractions"]["ge_0p95"]))
ts.append("| recorded transfer statistic C06 receiver d≥0.5 fraction (generation time) | 0.11343 |")
ts.append("")
ts.append("![Figure 5](figures/fig05_C06_terminal_damage_histogram.png)")
ts.append("")
ts.append("**Figure 5** (REAL NUMBERS, C06 only).")
ts.append("")
ts.append("**Crack front.** Recorded terminal tips exist only for C04, C05 and C06 (in the generation records of the following cycles); "
          "the C06 tip was re-verified locally by the package rule (max-x node with d ≥ 0.95), reproducing the recorded coordinates to "
          "%.1e / %.1e mm (deck coordinate rounding). C02 and C03 terminal tips are **NOT AVAILABLE** (NA-03)."
          % (damage_summary["tip_abs_diff_mm"][0], damage_summary["tip_abs_diff_mm"][1]))
ts.append("")
ts.append("| Cycle terminal | tip_x (mm) | tip_y (mm) | terminal u2 (mm) | chord from notch root (10, 70) (mm) | Δ chord from previous recorded tip (mm) | Source |")
ts.append("|---|---|---|---|---|---|---|")
for r in crack_rows:
    ts.append("| %s | %s | %s | %.5f | %s | %s | %s |" % (
        r["cycle"], fmt(r["tip_x_mm"], 4), fmt(r["tip_y_mm"], 4), r["terminal_u2_mm"],
        fmt(r["chord_from_notch_root_mm"], 3), fmt(r["delta_chord_from_prev_recorded_tip_mm"], 3),
        r["source_status"]))
ts.append("")
ts.append("Additional derived measure at the C06 terminal state only: using the package definition "
          "(`portable_common.damage_geometry`, d ≥ 0.95, x ≥ 10 mm, bin width l0 = 0.285 mm, centroid polyline) the damaged-extent "
          "centreline length is **%.2f mm** over %d x-bins (first centre (%.2f, %.2f), last centre (%.2f, %.2f)). "
          "This is a geometric diagnostic of the damaged region, not an accumulated crack-growth arc, and no crack path exists "
          "between the recorded tips." % (
              damage_summary["crack_arc_length_mm_derived"], damage_summary["crack_arc_n_bins"],
              damage_summary["crack_arc_first_centre"][0], damage_summary["crack_arc_first_centre"][1],
              damage_summary["crack_arc_last_centre"][0], damage_summary["crack_arc_last_centre"][1]))
ts.append("")
ts.append("![Figure 6](figures/fig06_crack_front_positions.png)")
ts.append("")
ts.append("**Figure 6** (geometry from the corridor generator constants; only three recorded tip positions; C02/C03 labelled NOT AVAILABLE).")
ts.append("")
ts.append("## 6. Energy continuity (UEL energy decomposition)")
ts.append("")
ts.append("`uel_energy_balance.csv` exists locally only for C05 and C06 (rows = accepted increments + hold row, matching the `.sta` "
          "accepted-increment counts exactly: 187 = 1 + 186 and 270 = 1 + 269). For C02–C04 the file is **NOT AVAILABLE** locally "
          "(the C03 harvest receipt records it present remotely, 43 243 bytes, not downloaded).")
ts.append("")
e5h = energy_cont["C05"]["hold"]
e5t = energy_cont["C05"]["terminal"]
e6h = energy_cont["C06"]["hold"]
e6t = energy_cont["C06"]["terminal"]
ts.append("| Cycle / row | E_elastic (kN·mm) | E_fracture (kN·mm) | E_total (kN·mm) |")
ts.append("|---|---|---|---|")
ts.append("| C05 Step-1 hold (inc 1) | %.6f | %.6f | %.6f |" % (e5h["e_elastic"], e5h["e_fracture"], e5h["e_total"]))
ts.append("| C05 Step-2 terminal (inc 186) | %.6f | %.6f | %.6f |" % (e5t["e_elastic"], e5t["e_fracture"], e5t["e_total"]))
ts.append("| C06 Step-1 hold (inc 1) | %.6f | %.6f | %.6f |" % (e6h["e_elastic"], e6h["e_fracture"], e6h["e_total"]))
ts.append("| C06 Step-2 terminal (inc 269) | %.6f | %.6f | %.6f |" % (e6t["e_elastic"], e6t["e_fracture"], e6t["e_total"]))
ts.append("")
ts.append("Continuity (delta = (receiver hold − donor terminal)/donor terminal × 100), C06 vs C05 donor:")
ts.append("")
ts.append("| Component | Δ (%) | within ±5 % |")
ts.append("|---|---|---|")
ts.append("| E_elastic | %+.2f | %s |" % (c06_deltas["e_elastic_pct"], "yes" if abs(c06_deltas["e_elastic_pct"]) <= 5 else "no"))
ts.append("| E_fracture | %+.2f | %s |" % (c06_deltas["e_fracture_pct"], "yes" if abs(c06_deltas["e_fracture_pct"]) <= 5 else "no"))
ts.append("| E_total | %+.2f | %s |" % (c06_deltas["e_total_pct"], "yes" if abs(c06_deltas["e_total_pct"]) <= 5 else "no"))
ts.append("")
ts.append("These derived values reproduce the recorded `C06_ENERGY_CONTINUITY_1428721.json` deltas within %.3g percentage points. "
          "Within-cycle evolution (hold → terminal): C05 E_total +%.2f %%, E_fracture +%.2f %%; C06 E_total +%.2f %%, E_fracture +%.2f %%. "
          "The C05 continuity delta (donor C04 terminal → C05 hold) cannot be computed: the C04 terminal energy row is not available locally (NA-04/NA-05)."
          % (agent1_cmp["max_abs_diff_pct"],
             energy_cont["C05"]["within_cycle_change_pct"]["e_total"],
             energy_cont["C05"]["within_cycle_change_pct"]["e_fracture"],
             energy_cont["C06"]["within_cycle_change_pct"]["e_total"],
             energy_cont["C06"]["within_cycle_change_pct"]["e_fracture"]))
ts.append("")
ts.append("![Figure 4](figures/fig04_energy_balance_C05_C06.png)")
ts.append("")
ts.append("**Figure 4** (REAL NUMBERS, C05 and C06 only).")
ts.append("")
ts.append("## 7. Cross-campaign corroboration (kept separate from the prospective evidence)")
ts.append("")
ts.append("`docs/supervisor_reports/2026-12-14_case3_method_c_detailed/data/rp_history_all_cycles.json` is a historical record derived from a "
          "separate HPC Method C Case 3 campaign (ODB paths under `cost_analysis_extended/case3_method_c/`). It is **not** part of the "
          "prospective job chain; it is used only as corroboration. The prospective C02 and C03 transitions used historical receiver meshes and "
          "the historical cycle 2/3/4 terminal states reproduce the prospective terminal states:")
ts.append("")
ts.append("| Prospective cycle | Historical cycle index | Historical terminal u2 (mm) | Historical terminal RF2 (kN) | Prospective terminal u2 (mm) | Prospective terminal RF2 (kN) | |Δu2| (mm) | |ΔRF2| (kN) |")
ts.append("|---|---|---|---|---|---|---|---|")
for h in hist_cmp:
    ts.append("| %s | %d | %.8f | %.7f | %.8f | %.7f | %.2e | %.2e |" % (
        h["prospective_cycle"], h["historical_cycle_index"], h["historical_terminal_u2_mm"], h["historical_terminal_rf2_kN"],
        h["prospective_terminal_u2_mm"], h["prospective_terminal_rf2_kN"], h["abs_diff_u2_mm"], h["abs_diff_rf2_kN"]))
ts.append("")
ts.append("The historical cycle 5 (terminal 1.8954 kN at u2 = 0.1000044 mm) differs from the prospective C05 (1.9194 kN at u2 = 0.10004 mm), "
          "consistent with the recorded change of receiver class at C05 (first fresh mesh); the difference is reported, not interpreted here.")
ts.append("")
ts.append("## 8. Computational cost (measured, missing parts labelled)")
ts.append("")
ts.append("| Cycle | PBS job | Queue wait (s) | Exec wall (s) | Abaqus wallclock (s) | Abaqus CPU total (s) | Wall per accepted inc (s) | CPU per accepted inc (s) | Min memory est. Step-2 (MB) | DAT warnings |")
ts.append("|---|---|---|---|---|---|---|---|---|---|")
for cr in cost_rows:
    ts.append("| %s | %s | %s | %.1f | %s | %s | %.3f | %s | %s | %s |" % (
        cr["cycle"], cr["pbs_job_id"],
        ("%.1f" % cr["queue_wait_s"]) if cr["queue_wait_s"] is not None else "—",
        cr["exec_wall_s"],
        fmt(cr["abaqus_jobtime_wallclock_s"], 0),
        fmt(cr["abaqus_cpu_total_s"], 0),
        cr["exec_wall_s_per_accepted_increment"],
        ("%.3f" % cr["cpu_s_per_accepted_increment"]) if cr["cpu_s_per_accepted_increment"] else "—",
        fmt(cr["memory_min_required_step2_MB"], 0),
        fmt(cr["dat_warnings"], 0)))
ts.append("")
ts.append("Notes: queue wait = launch epoch in `exec_record` minus `HPC_JOB_LEDGER.csv` Submit_Time; exec wall is the guarded-wrapper "
          "measurement; Abaqus wallclock/CPU come from the `JOB TIME SUMMARY` of each `.dat`; the memory figure is Abaqus' own "
          "minimum-memory *estimate*, not a measured resident set. PBS `resources_used_*` accounting exists only for C03 "
          "(walltime 00:24:47, cput 00:24:25, mem 1 251 320 kb, host mnode098/0; from the C03 harvest receipt) — for the other four cycles this is "
          "NOT AVAILABLE (NA-07/NA-08). All solves were 1 CPU, 16 GB request, serial.")
ts.append("")
ts.append("## 9. What is NOT available or unverified (must be quoted as such)")
ts.append("")
for na in NOT_AVAILABLE:
    ts.append("* **%s — %s** (%s): %s" % (na["id"], na["item"], na["scope"], na["reason"]))
ts.append("")
ts.append("## 10. Definitions, identities and provenance")
ts.append("")
ts.append("* LPF is the Riks load proportionality factor, not the cumulative arc parameter. The `step_time_LPF` donor-identity fields of "
          "the recorded generation records are actually the cumulative RIKS arc-length parameter (explicitly corrected in the C07 closure record); "
          "this pack keeps the two quantities separate (`lpf_terminal_dat` vs `riks_arc_total_terminal`). As a check, the recorded donor-identity "
          "arc values (18.2449 / 18.0411 / 5.7851 / 8.3881 for C03 / C04 / C05 / C06) match the `.dat` TOTAL ARC LENGTH printed at each terminal "
          "increment (18.2 / 18.0 / 5.79 / 8.39; the `.dat` prints only ~3 significant figures).")
ts.append("* Every quoted value is one row of `C02_C06_PROVENANCE.csv` with status, source file, SHA-256 and field/line basis; every input "
          "file is in `C02_C06_PROVENANCE_FILES.csv`.")
ts.append("* Integrity: all 25 local solve-evidence files match the SHA-256 recorded in the corresponding solve receipts; the C05/C06 "
          "uel_energy_balance.csv copies match their recorded hashes; the C06 terminal-state copy matches the recorded C07 donor hash.")
ts.append("* No UUID is asserted; cycle identities are the PBS job ids and SHA-256 hashes quoted throughout.")
ts.append("")
ts.append("### Figure production status")
ts.append("")
ts.append("| Figure | File | Data basis | Status |")
ts.append("|---|---|---|---|")
for i, fg in enumerate(FIGS, start=1):
    ts.append("| %s | `%s` | %s | %s |" % (fg["title"], fg["file"], fg["data"], fg["status"]))
ts.append("")
ts.append("All six figures were produced by matplotlib in this operation from the real numbers in the CSVs; no curve, "
          "interpolation or synthetic point was added.")

with open(os.path.join(OUT, "THESIS_SECTION_C02_C06.md"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(ts) + "\n")

# ----------------------------------------------------------------------------
# master JSON
# ----------------------------------------------------------------------------
# finalise provenance files table
prov_files_rows = []
for rp, d_ in sorted(PROV_FILES.items()):
    prov_files_rows.append(dict(path=rp, sha256=d_["sha256"], bytes=d_["bytes"],
                                roles=";".join(d_["roles"]), notes=d_["notes"]))

master = {
    "record": "C02_C06_THESIS_READY_EVIDENCE_PACK_V1",
    "operation_id": "C02_C06_THESIS_READY_EVIDENCE_PACK_V1",
    "generated_utc": GEN_UTC,
    "execution_mode": "OFFLINE: 0 PBS submissions, no SSH, no solver, no commit",
    "scope": "Accepted prospective Method C Case 3 transitions C02..C06 (PBS jobs 1428628, 1428658, 1428684, 1428697, 1428721)",
    "priority_context": {
        "source": rel(ORCH48),
        "source_sha256": sha256_file(ORCH48),
        "reviewed_commit": "28d8c961ef5a01c8d1c7dd90beef64ba370d7119",
        "deadline_priority_priority_0_item": "Prepare thesis-ready C02-C06 results from authentic existing evidence without waiting for complete fracture.",
        "first_thesis_draft_deadline": "2026-12-17",
        "final_thesis_submission": "2027-01-13",
        "completion_policy": "The draft deadline does not waive scientific gates; deliver the verified partial Method C demonstration through the last accepted cycle and explicitly describe remaining numerical limitations.",
    },
    "headline_findings": [
        "All five prospective transitions C02..C06 completed successfully (Abaqus verdict and COMPLETED_WITH_QUALIFIED_ADVANCEMENT verified locally in the .sta/.dat files) and every local solve-evidence file matches its recorded SHA-256.",
        "Every accepted increment of all five Step-2 RIKS branches is parsed from the local .dat files (483/444/515/186/269 accepted increments; 41/22/47/19/29 cutback re-attempts; .dat and .sta agree on the LPF history).",
        "Matched-load continuity of the receiver Step-1 hold against the donor terminal force is -1.15 % (C03), -1.83 % (C04), -1.47 % (C05), -2.14 % (C06): all pass the ±5 % gate; C02 donor-side is only available from a separate historical campaign record (-0.31 %, labelled cross-campaign).",
        "Mesh grows 8 359 -> 10 287 -> 11 841 -> 13 855 -> 15 034 physical elements over C02..C06; C02..C04 reuse historical receiver meshes, C05 and C06 are fresh CAE corridor meshes.",
        "Energy continuity is recoverable locally only for C06 vs C05: dE_elastic -2.18 %, dE_fracture +1.05 %, dE_total -0.45 % (all within ±5 %); C02..C04 energy balance files are not local.",
        "Damage fields are local only for C06 terminal (max d = 1.0; 1 716 nodes d>=0.5 = 11.38 %; 558 nodes d>=0.95 = 3.70 %); C02..C05 damage fields are NOT AVAILABLE.",
        "Crack-tip coordinates exist only for C04/C05/C06 terminals ((26.1553,68.2985), (29.7897,67.1502), (32.2249,65.7640) mm); the C06 tip was re-verified locally by the package d>=0.95 max-x rule; C02/C03 tips NOT AVAILABLE; severance never reached.",
        "Measured cost is available for all five solves from the guarded exec records and Abaqus job-time summaries (wall 1297/1483/2070/835/1339 s; CPU 1270/1450/2040/816/1310 s) and PBS accounting for C03 only.",
    ],
    "cycles": cycles_out,
    "matched_load_continuity": {
        "definition": "delta_pct = (receiver Step-1-Hold terminal RF2 - donor Step-2 terminal RF2)/donor Step-2 terminal RF2 * 100; direct printed points at near-matched u2, no interpolation; gate |delta| <= 5 %",
        "rows": matched_rows,
    },
    "mesh_evolution_table": mesh_rows,
    "crack_front_table": crack_rows,
    "crack_front_definitions": {
        "tip_rule": "max-x physical node among nodes with d >= 0.95 in the terminal frame (portable_common.damage_geometry)",
        "notch_root_mm": list(NOTCH_ROOT),
        "geometry_source": rel(CORRIDOR_GEN),
        "l0_mm": l0,
        "notch_length_mm": a_notch,
        "note": "only three recorded tip positions exist (C04, C05, C06 terminals); no crack path exists between them; the C06 arc-length value is a geometric diagnostic of the damaged region.",
    },
    "energy_continuity": {
        "definition": "delta_pct = (receiver_step1_hold_E - donor_terminal_E)/donor_terminal_E * 100 (historical Case 3 energy gate form)",
        "cycles": energy_continuity_table,
        "c05_local_csvs": energy_cont["C05"],
        "c06_local_csvs": energy_cont["C06"],
        "c06_recorded_vs_derived_check": agent1_cmp,
    },
    "damage_terminal_C06": damage_summary,
    "riks_arc_recorded_vs_dat_corroboration": arc_corro,
    "computational_cost": cost_rows,
    "historical_cross_campaign_corroboration": {
        "source_file": rel(HIST_FILE),
        "source_sha256": sha256_file(HIST_FILE),
        "status": "CORROBORATION_ONLY_SEPARATE_CAMPAIGN; not a prospective job",
        "rows": hist_cmp,
        "note": "The historical record derives from ODB paths under /scratchtemp/pr21vyci/runs/cost_analysis_extended/case3_method_c/. It reproduces the prospective C02 hold and the C02/C03/C04 terminal states but differs at cycle 5 (prospective first fresh mesh).",
    },
    "integrity_verification": {
        "receipt_hash_matches_per_cycle": ver_summary,
        "all_local_solve_evidence_hashes_match_receipts": all_match,
        "c05_energy_csv_sha_match_recorded": sha256_file(C05_ENERGY) == "9465F904A22D5446501B931DD762D2AA7AAA5AEB5E04366D15CF27C317C07755",
        "c06_energy_csv_sha_match_recorded": sha256_file(C06_ENERGY) == "F083F97C4EB367161763F09382B07E54F8A9D74E44925BAE21FA09E02BD0A423",
        "c06_terminal_state_sha_match_recorded_c07_donor": c06_state_sha == "F89A7FA1DFC25F9387017617FCD6EDD02495E08B086044D26F9A499A3FF67FBE",
    },
    "provenance_files": prov_files_rows,
    "provenance_values": PROV_VALUES,
    "not_available": NOT_AVAILABLE,
    "figures": FIGS,
    "outputs": sorted([
        "C02_C06_EVIDENCE_PACK.json", "C02_C06_FORCE_DISPLACEMENT.csv", "C02_C06_CYCLE_SUMMARY.csv",
        "C02_C06_MESH_EVOLUTION.csv", "C02_C06_MATCHED_LOAD_CONTINUITY.csv", "C02_C06_UEL_ENERGY_BALANCE.csv",
        "C02_C06_ENERGY_CONTINUITY.csv", "C02_C06_CRACK_FRONT.csv", "C02_C06_COMPUTATIONAL_COST.csv",
        "C02_C06_PROVENANCE.csv", "C02_C06_PROVENANCE_FILES.csv", "C02_C06_NOT_AVAILABLE.csv",
        "THESIS_SECTION_C02_C06.md", "README.md", "build_thesis_pack.py",
    ] + [os.path.basename(fg["file"]) for fg in FIGS if fg.get("file")]),
    "parser_errors": errors,
}

with open(os.path.join(OUT, "C02_C06_EVIDENCE_PACK.json"), "w", encoding="utf-8") as fh:
    json.dump(master, fh, indent=2, allow_nan=False, default=str)

# also refresh provenance files CSV (now includes late registrations)
write_csv("C02_C06_PROVENANCE_FILES.csv", prov_files_rows)
write_csv("C02_C06_PROVENANCE.csv", PROV_VALUES)

# copy the builder into the pack
import shutil
shutil.copyfile(os.path.abspath(__file__), os.path.join(OUT, "build_thesis_pack.py"))

print("BUILD DONE", GEN_UTC)
print("errors:", errors)
for cyc in cyc_keys:
    c = cycles_out[cyc]
    f = c["force_displacement"]
    print("%s job %s accepted %d cutbacks %d hold(%.4f,%.4f) term(%.6f,%.5f) lpf %.4g arc %s datsta %.2e term_match %s" % (
        cyc, c["pbs_job_id"], f["n_step2_accepted_increments"], f["cutback_attempts_step2"],
        f["u2_hold_mm"], f["rf2_hold_kN"], f["u2_terminal_mm"], f["rf2_terminal_kN"],
        f["lpf_terminal_dat"], f["riks_arc_total_terminal"], f["dat_vs_sta_lpf_max_abs_diff"], f["terminal_matches_receipt"]))
print("all hash match:", all_match, ver_summary)
for r in matched_rows:
    print("ML", r["cycle"], r["donor_cycle"], r["deviation_pct_derived"], r["recorded_deviation_pct"])
print("C06 energy deltas", c06_deltas, "agent1 maxdiff", agent1_cmp["max_abs_diff_pct"])
print("tips", {k: v["tip"] for k, v in tips.items()})
print("C06 damage", damage_summary["counts"], "arc", arc_len, "tip match", tip_match)
for h in hist_cmp:
    print("HIST", h["prospective_cycle"], h["historical_cycle_index"], h["abs_diff_u2_mm"], h["abs_diff_rf2_kN"])
print("n prov values", len(PROV_VALUES), "n prov files", len(prov_files_rows))
print("figs", [(f["file"], f["status"]) for f in FIGS])
for cr in cost_rows:
    print("COST", cr["cycle"], cr["queue_wait_s"], cr["exec_wall_s"], cr["abaqus_jobtime_wallclock_s"], cr["abaqus_cpu_total_s"],
          cr["exec_wall_s_per_accepted_increment"], cr["memory_min_required_step2_MB"], cr["dat_warnings"])
