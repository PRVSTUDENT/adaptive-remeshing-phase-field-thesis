# -*- coding: utf-8 -*-
"""
models/pandey_kumar_mode1/307_method_c_case3_stage_n_full_scale/stage_n_preflight_and_transfer.py
=================================================================================================
Pure-offline Stage N0/N1/N2 hardening module closing all Stage M review findings:
  - N0-LICENSE-01: Read-only license entitlement preflight gate (fails closed on
    unverified/unauthorized attribution such as Team-SolidSQUAD or unverified localhost
    FlexNet; zero Abaqus launches, zero license tampering);
  - N0-DECK-01: Strict serialized-deck validator explicitly rejecting NaN/Inf, duplicate
    node IDs, duplicate U5 element IDs, duplicate initial-condition records, missing node
    references, wrong U5 counts, mismatched SVARS(4) node ID, and |SVARS(5:6)-(x,y)| > 1e-12;
  - N0-DATACHECK-01: Fail-closed current-job datacheck validator requiring fresh DAT AND MSG,
    exact current-job completion marker, zero timeout, absence of generic-SUMMARY false pass,
    contradictory MSG failure rejection, and exact zero-vs-positive fatal error parsing;
  - N0-WATCHDOG-01: Accepted-increment inactivity monitor parsing .sta accepted rows only
    (failed 'U' attempts and generic output NEVER reset the 2-hour accepted-increment clock);
  - N1-ENDPOINT-01 & N1-RAW-BOUNDS-01: Strict 0.0575 mm prospective endpoint evaluation
    (rejecting premature 0.0560 mm stop / max-inc exhaustion) and independent exact raw [0,1]
    N2 donor eligibility gate (holding N2 on ANY raw value outside [0,1]);
  - N2-TRANSFER-01: Complete N2 transfer & initialization manifest separating mapped primal
    displacement, authentic nodal damage -> exact lower bounds, Package 297 R2 GP history,
    algorithmic multiplier reset, and L0-COMMONPOINT-01..03 sampled audit (incl. donor GPs).
"""

from __future__ import division, print_function

import importlib.util
import math
import os
import re
import sys

import numpy as np

PKG307_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(PKG307_DIR, "..", "..", ".."))
PKG305_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "305_method_c_case3_stage_l_full_scale")
PKG306_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "306_method_c_case3_stage_m_full_scale")


def _load(name, path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


sl = _load("pkg307_pkg305", os.path.join(PKG305_DIR, "stage_l_full_scale.py"))
ml = _load("pkg307_pkg306", os.path.join(PKG306_DIR, "stage_m_launcher.py"))


def verify_abaqus_license_entitlement_preflight(msg_sample_path=None, stdout_sample_path=None, authorized_org_patterns=None):
    """
    N0-LICENSE-01: Read-only license entitlement check (0 Abaqus launches, 0 license edits).
    Fails closed whenever an unauthorized distribution attribution (e.g. Team-SolidSQUAD)
    or unverified localhost 9999-token server is detected without explicit legitimate org match.
    """
    if authorized_org_patterns is None:
        authorized_org_patterns = ("TU Bergakademie Freiberg", "Bergakademie", "Dassault Systemes Academic")

    reasons = []
    observed_header = None
    observed_server = None

    if msg_sample_path and os.path.isfile(msg_sample_path):
        txt = open(msg_sample_path, "r", encoding="utf-8", errors="replace").read(4096)
        m = re.search(r"For use by\s+(.+)", txt)
        if m:
            observed_header = m.group(1).strip()
            if "solidsquad" in observed_header.lower():
                reasons.append("Unauthorized attribution in MSG header: '%s'" % observed_header)
            elif not any(pat.lower() in observed_header.lower() for pat in authorized_org_patterns):
                reasons.append("Unverified organization in MSG header: '%s'" % observed_header)
        else:
            reasons.append("Missing 'For use by ...' license attribution in MSG sample")
    else:
        reasons.append("No authenticated MSG license attribution sample supplied")

    if stdout_sample_path and os.path.isfile(stdout_sample_path):
        stxt = open(stdout_sample_path, "r", encoding="utf-8", errors="replace").read(4096)
        ms = re.search(r"from Flexnet server\s+(\S+)", stxt, re.I)
        if ms:
            observed_server = ms.group(1).strip().rstrip(".")
            if observed_server.lower() == "localhost" and "out of 9999" in stxt.lower():
                reasons.append("Unverified localhost FlexNet server with 9999 tokens")

    return {
        "licensed_execution_authorized": len(reasons) == 0,
        "code": "PASS" if len(reasons) == 0 else "N0_LICENSE_01_BLOCKED",
        "observed_msg_header": observed_header,
        "observed_flexnet_server": observed_server,
        "reasons": reasons,
    }


def validate_serialized_stage_n_deck_strict(inp_path, expected_n_phys=4671, expected_n_u5=4812, max_coord_err=1.0e-12):
    """
    N0-DECK-01: Direct fail-closed parser of actual serialized .inp on disk:
      - Enforces Abaqus 256-char line limit;
      - Explicitly rejects NaN / +/-Inf in ALL *NODE coordinates and ALL 22 *INITIAL CONDITIONS SVARS;
      - Rejects duplicate *NODE IDs, duplicate U11/U13/U5 element IDs, and duplicate *INITIAL CONDITIONS;
      - Rejects missing node references, wrong U5 count, mismatched SVARS(4) node ID,
        and |SVARS(5)-x| > max_coord_err or |SVARS(6)-y| > max_coord_err.
    """
    nodes = {}
    u11 = {}
    u13 = {}
    u5 = {}
    init_sol = {}
    mode = None
    cur_eid = None
    max_line_len = 0

    def _parse_finite_float(tok, ctx):
        v = float(tok)
        if not math.isfinite(v):
            raise ValueError("N0-DECK-01 non-finite float (%r) at %s" % (tok, ctx))
        return v

    with open(inp_path, "r", encoding="utf-8", errors="replace") as fh:
        for ln_no, raw in enumerate(fh, start=1):
            line = raw.rstrip("\r\n")
            if len(line) > max_line_len:
                max_line_len = len(line)
            if len(line) > 256:
                raise ValueError("N0-DECK-01 Abaqus 256-char limit exceeded at line %d (len=%d)" % (ln_no, len(line)))
            s = line.strip()
            if not s or s.startswith("**"):
                continue
            up = s.upper()
            if up.startswith("*"):
                mode = None
                cur_eid = None
                if up.startswith("*NODE") and not any(up.startswith(k) for k in ("*NODE OUTPUT", "*NODE PRINT", "*NODE FILE")):
                    mode = "NODE"
                elif up.startswith("*ELEMENT"):
                    if "TYPE=U11" in up:
                        mode = "U11"
                    elif "TYPE=U13" in up:
                        mode = "U13"
                    elif "TYPE=U5" in up:
                        mode = "U5"
                elif up.startswith("*INITIAL CONDITIONS") and "TYPE=SOLUTION" in up:
                    mode = "INIT_SOL"
                continue

            parts = [p.strip() for p in s.split(",") if p.strip()]
            if mode == "NODE":
                nid = int(parts[0])
                if nid in nodes:
                    raise ValueError("N0-DECK-01 duplicate *NODE ID %d at line %d" % (nid, ln_no))
                x = _parse_finite_float(parts[1], "NODE %d x (line %d)" % (nid, ln_no))
                y = _parse_finite_float(parts[2], "NODE %d y (line %d)" % (nid, ln_no))
                nodes[nid] = (x, y)
            elif mode == "U11":
                eid = int(parts[0])
                if eid in u11:
                    raise ValueError("N0-DECK-01 duplicate U11 element ID %d" % eid)
                u11[eid] = tuple(int(p) for p in parts[1:5])
            elif mode == "U13":
                eid = int(parts[0])
                if eid in u13:
                    raise ValueError("N0-DECK-01 duplicate U13 element ID %d" % eid)
                u13[eid] = tuple(int(p) for p in parts[1:4])
            elif mode == "U5":
                eid = int(parts[0])
                if eid in u5:
                    raise ValueError("N0-DECK-01 duplicate U5 element ID %d" % eid)
                u5[eid] = int(parts[1])
            elif mode == "INIT_SOL":
                if cur_eid is None or len(init_sol[cur_eid]) >= 22:
                    cur_eid = int(parts[0])
                    if cur_eid in init_sol:
                        raise ValueError("N0-DECK-01 duplicate *INITIAL CONDITIONS for element %d" % cur_eid)
                    init_sol[cur_eid] = [_parse_finite_float(p, "INIT_SOL elem %d (line %d)" % (cur_eid, ln_no)) for p in parts[1:]]
                else:
                    init_sol[cur_eid].extend(_parse_finite_float(p, "INIT_SOL elem %d (line %d)" % (cur_eid, ln_no)) for p in parts)

    if len(u11) + len(u13) != expected_n_phys:
        raise ValueError("N0-DECK-01 physical element count %d != expected %d" % (len(u11) + len(u13), expected_n_phys))
    if len(u5) != expected_n_u5:
        raise ValueError("N0-DECK-01 U5 element count %d != expected %d" % (len(u5), expected_n_u5))

    # Verify every physical element references existing nodes and every phase node has unique U5
    phase_nids = set()
    for emap in (u11, u13):
        for eid, conn in emap.items():
            for n in conn:
                if n not in nodes:
                    raise ValueError("N0-DECK-01 elem %d references missing node %d" % (eid, n))
                phase_nids.add(n)

    u5_nids = set()
    max_dx = 0.0
    max_dy = 0.0
    for u5_eid, nid in u5.items():
        if nid not in nodes:
            raise ValueError("N0-DECK-01 U5 elem %d references missing node %d" % (u5_eid, nid))
        if nid not in phase_nids:
            raise ValueError("N0-DECK-01 U5 elem %d attached to non-phase node %d" % (u5_eid, nid))
        if nid in u5_nids:
            raise ValueError("N0-DECK-01 duplicate U5 mapping for node %d" % nid)
        u5_nids.add(nid)
        sv = init_sol.get(u5_eid)
        if sv is None or len(sv) != 22:
            raise ValueError("N0-DECK-01 U5 elem %d missing 22 SVARS" % u5_eid)
        if int(round(sv[3])) != nid:
            raise ValueError("N0-DECK-01 U5 elem %d SVARS(4)=%r != node %d" % (u5_eid, sv[3], nid))
        if not (0.0 <= sv[0] <= sv[1] <= 1.0):
            raise ValueError("N0-DECK-01 U5 elem %d infeasible bounds [%r, %r]" % (u5_eid, sv[0], sv[1]))
        x, y = nodes[nid]
        dx = abs(sv[4] - x)
        dy = abs(sv[5] - y)
        max_dx = max(max_dx, dx)
        max_dy = max(max_dy, dy)
        if dx > max_coord_err or dy > max_coord_err:
            raise ValueError("N0-DECK-01 U5 elem %d (nid %d) coord error dx=%.3e dy=%.3e > %.3e" % (
                u5_eid, nid, dx, dy, max_coord_err
            ))

    if u5_nids != phase_nids:
        raise ValueError("N0-DECK-01 U5 node set mismatch: missing=%d extra=%d" % (
            len(phase_nids - u5_nids), len(u5_nids - phase_nids)
        ))

    # Also invoke Package 305 general structural validator
    base_val = sl.validate_serialized_stage_l_deck(inp_path, expected_n_phys=expected_n_phys, expected_n_u5=expected_n_u5)
    return {
        "strict_deck_valid": True,
        "inp_sha256": base_val["inp_sha256"],
        "n_nodes": len(nodes),
        "n_phys": len(u11) + len(u13),
        "n_u5": len(u5),
        "max_dx_mm": float(max_dx),
        "max_dy_mm": float(max_dy),
        "max_line_len_chars": int(max_line_len),
    }


def validate_datacheck_completed_strict_v2(
    dc_rc,
    dc_stdout,
    dc_dat_path,
    dc_msg_path,
    expected_dc_job_name,
    min_mtime_epoch=None,
    timed_out_reason=None,
    require_no_active_solvers=True,
):
    """
    N0-DATACHECK-01: Hardened fail-closed current-job datacheck gate requiring:
      - dc_rc == 0 AND timed_out_reason is None;
      - Exact current-job completion 'Abaqus JOB <expected_dc_job_name> COMPLETED' in stdout;
      - Fresh (mtime >= min_mtime_epoch) non-empty _DC.dat AND _DC.msg;
      - Positive 'ANALYSIS DATACHECK COMPLETE' in _DC.dat (rejecting generic 'DATA CHECK'/'SUMMARY');
      - Zero '***ERROR' and zero positive error counts in BOTH _DC.dat AND _DC.msg (handling '0 FATAL ERRORS' safely);
      - Absence of user-subroutine termination ('terminated from a user subroutine' / 'ERROR:') in _DC.msg;
      - Verified exit of solver processes.
    """
    reasons = []
    if timed_out_reason is not None:
        reasons.append("datacheck timed out: %s" % timed_out_reason)
    if dc_rc != 0:
        reasons.append("non-zero returncode=%d" % dc_rc)

    out = dc_stdout or ""
    out_l = out.lower()
    for bad in (
        "abaqus error",
        "problem during linking",
        "problem during compilation",
        "exited with error",
        "aborted with system error",
        "not recognized as an internal",
        "fatal error",
    ):
        if bad in out_l:
            reasons.append("stdout contains failure marker '%s'" % bad)

    exact_comp_re = re.compile(r"Abaqus\s+JOB\s+" + re.escape(expected_dc_job_name) + r"\s+COMPLETED\b")
    if not exact_comp_re.search(out):
        reasons.append("stdout missing exact current-job completion marker for '%s'" % expected_dc_job_name)

    # Check _DC.dat strictly
    if not dc_dat_path or not os.path.isfile(dc_dat_path):
        reasons.append("missing _DC.dat: %s" % dc_dat_path)
    elif os.path.getsize(dc_dat_path) <= 0:
        reasons.append("empty _DC.dat: %s" % dc_dat_path)
    else:
        if min_mtime_epoch is not None and os.path.getmtime(dc_dat_path) < (min_mtime_epoch - 1.0):
            reasons.append("stale _DC.dat (mtime < launch)")
        dat_txt = open(dc_dat_path, "r", encoding="utf-8", errors="replace").read()
        if "ANALYSIS DATACHECK COMPLETE" not in dat_txt.upper():
            reasons.append("_DC.dat missing exact 'ANALYSIS DATACHECK COMPLETE' (generic SUMMARY/DATA CHECK rejected)")
        if "***ERROR" in dat_txt:
            reasons.append("_DC.dat contains '***ERROR'")
        for pat in (r"WITH\s+(\d+)\s+FATAL\s+ERROR", r"WITH\s+(\d+)\s+ERROR\s+MESSAGES"):
            for m in re.finditer(pat, dat_txt, re.I):
                if int(m.group(1)) > 0:
                    reasons.append("_DC.dat reports positive error count (%s)" % m.group(0))

    # Independently check _DC.msg strictly
    if not dc_msg_path or not os.path.isfile(dc_msg_path):
        reasons.append("missing _DC.msg: %s" % dc_msg_path)
    elif os.path.getsize(dc_msg_path) <= 0:
        reasons.append("empty _DC.msg: %s" % dc_msg_path)
    else:
        if min_mtime_epoch is not None and os.path.getmtime(dc_msg_path) < (min_mtime_epoch - 1.0):
            reasons.append("stale _DC.msg (mtime < launch)")
        msg_txt = open(dc_msg_path, "r", encoding="utf-8", errors="replace").read()
        if "***ERROR" in msg_txt:
            reasons.append("_DC.msg contains '***ERROR'")
        if "terminated from a user subroutine" in msg_txt.lower():
            reasons.append("_DC.msg reports user-subroutine termination")
        if re.search(r"^\s*ERROR:", msg_txt, re.M):
            reasons.append("_DC.msg contains explicit 'ERROR:' line")

    if require_no_active_solvers:
        orph = ml.check_no_orphan_abaqus_solvers()
        if not orph["clean"]:
            reasons.append("active Abaqus solver processes still running: %r" % (orph["active_solver_processes"],))

    return {"passed": len(reasons) == 0, "reasons": reasons, "expected_dc_job_name": expected_dc_job_name}


def count_accepted_sta_increments(sta_path):
    """
    N0-WATCHDOG-01: Count ONLY genuinely accepted increments in Abaqus .sta file.
    Failed attempts ('1U', '2U', ...) and headers/warnings are strictly excluded so
    they NEVER reset the 2-hour accepted-increment inactivity watchdog.
    """
    if not sta_path or not os.path.isfile(sta_path):
        return 0
    cnt = 0
    with open(sta_path, "r", encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            toks = raw.strip().split()
            if len(toks) < 6:
                continue
            if not (toks[0].isdigit() and toks[1].isdigit()):
                continue
            att_tok = toks[2]
            if att_tok.upper().endswith("U"):
                continue  # Rejected attempt does NOT count!
            if att_tok.isdigit():
                cnt += 1
    return cnt


class AcceptedIncrementWatchdog(object):
    """
    N0-WATCHDOG-01: Tracks accepted-increment progress strictly separately from stdout
    chatter or rejected attempts, enforcing both the 2h accepted-increment inactivity
    limit and the 8h individual solver wall limit.
    """

    def __init__(self, launch_epoch, inactivity_limit_s=7200.0, total_wall_limit_s=28800.0):
        self.launch_epoch = float(launch_epoch)
        self.last_accepted_epoch = float(launch_epoch)
        self.last_accepted_count = 0
        self.inactivity_limit_s = float(inactivity_limit_s)
        self.total_wall_limit_s = float(total_wall_limit_s)

    def poll(self, sta_path, now_epoch):
        now = float(now_epoch)
        cur_cnt = count_accepted_sta_increments(sta_path)
        if cur_cnt > self.last_accepted_count:
            self.last_accepted_count = cur_cnt
            self.last_accepted_epoch = now
        if (now - self.launch_epoch) > self.total_wall_limit_s:
            return {"expired": True, "reason": "TOTAL_WALL_LIMIT_EXCEEDED_%.0fs" % self.total_wall_limit_s, "accepted_increments": self.last_accepted_count}
        if (now - self.last_accepted_epoch) > self.inactivity_limit_s:
            return {"expired": True, "reason": "ACCEPTED_INCREMENT_INACTIVITY_EXCEEDED_%.0fs" % self.inactivity_limit_s, "accepted_increments": self.last_accepted_count}
        return {"expired": False, "reason": None, "accepted_increments": self.last_accepted_count}


def evaluate_n1_donor_eligibility(
    completed_successfully,
    all_increments_pass_strict_gates,
    chron_u2_step2,
    raw_term_min_d,
    raw_term_max_d,
    step2_max_inc_limit=250,
    target_u2_mm=0.0575,
    endpoint_tol_mm=1.0e-4,
    feas_tol=1.0e-7,
    min_damage_for_driver=0.5,
):
    """
    N1-ENDPOINT-01 & N1-RAW-BOUNDS-01:
      - Requires completed_successfully AND non-exhausted Step-2 increment count AND
        attainment of prescribed 0.0575 mm endpoint (within endpoint_tol_mm = 1e-4 mm);
      - Separates general coupled N1 pass from STRICT exact raw [0.0, 1.0] N2 eligibility
        (holding N2 if ANY raw nodal damage lies outside [0.0, 1.0], even within feas_tol).
    """
    n_step2 = len(chron_u2_step2)
    max_inc_exhausted = (n_step2 >= int(step2_max_inc_limit))
    reached_endpoint = bool(chron_u2_step2) and (max(chron_u2_step2) >= (target_u2_mm - endpoint_tol_mm))
    terminal_u2 = float(chron_u2_step2[-1]) if chron_u2_step2 else 0.0

    within_solver_tol = (raw_term_min_d >= -feas_tol) and (raw_term_max_d <= 1.0 + feas_tol)
    exact_raw_0_1 = (raw_term_min_d >= 0.0) and (raw_term_max_d <= 1.0)
    damage_driver_triggered = (raw_term_max_d >= min_damage_for_driver)

    n1_endpoint_pass = bool(completed_successfully and (not max_inc_exhausted) and reached_endpoint)
    n1_coupled_pass = bool(n1_endpoint_pass and all_increments_pass_strict_gates and within_solver_tol and damage_driver_triggered)
    n2_authorized_exact_raw = bool(n1_coupled_pass and exact_raw_0_1)

    hold_reasons = []
    if not completed_successfully:
        hold_reasons.append("solver did not complete successfully")
    if max_inc_exhausted:
        hold_reasons.append("Step-2 max_inc=%d exhausted" % step2_max_inc_limit)
    if not reached_endpoint:
        hold_reasons.append("prescribed 0.0575 mm endpoint not attained (max_u2=%.6f mm)" % (max(chron_u2_step2) if chron_u2_step2 else 0.0))
    if not all_increments_pass_strict_gates:
        hold_reasons.append("one or more accepted increments failed coupled equilibrium/KKT gates")
    if not damage_driver_triggered:
        hold_reasons.append("max_d=%.4f < 0.5 damage-driver threshold" % raw_term_max_d)
    if not exact_raw_0_1:
        hold_reasons.append("N1-RAW-BOUNDS-01: raw terminal damage [%.3e, %.9f] outside exact [0.0, 1.0]; hold N2 without clipping" % (raw_term_min_d, raw_term_max_d))

    return {
        "n1_endpoint_pass": n1_endpoint_pass,
        "n1_coupled_pass": n1_coupled_pass,
        "exact_raw_0_1_admissible": exact_raw_0_1,
        "within_solver_feas_tol": within_solver_tol,
        "n2_authorized_exact_raw": n2_authorized_exact_raw,
        "terminal_u2_mm": terminal_u2,
        "max_step2_u2_mm": max(chron_u2_step2) if chron_u2_step2 else 0.0,
        "max_inc_exhausted": max_inc_exhausted,
        "hold_reasons": hold_reasons,
    }


def build_stage_n2_transfer_manifest(
    donor_step,
    donor_inc,
    donor_state_sha256,
    donor_u2_mm,
    donor_rf2_kN,
    donor_nodes, donor_quads, donor_tris, donor_d,
    recv_nodes, recv_quads, recv_tris, recv_lb,
    gp_transfer_audit,
    tol=1.0e-7,
):
    """
    N2-TRANSFER-01 & L0-COMMONPOINT-01..03:
    Build an explicit auditable transfer manifest distinguishing:
      - Primal mechanical displacement (audited; receiver Step-1-Hold imposes exact donor u2 BC);
      - Authentic nodal damage -> receiver irreversible lower bounds lb (exact [0,1] verified);
      - Reconstructed Package 297 R2 GP history H >= 0 (100% GP coverage);
      - Reset algorithmic multiplier lam = 0.0 (recomputed by coupled Step-1-Hold equilibrium);
      - Common-point sampling audit across donor nodes, receiver nodes, donor GPs, receiver GPs,
        and wake interior samples (explicitly labeled as finite-sample audit, not analytical proof).
    """
    cp = sl.audit_common_point_transfer_irreversibility(
        donor_nodes, donor_quads, donor_tris, donor_d,
        recv_nodes, recv_quads, recv_tris, recv_lb,
        tol=tol,
    )
    # L0-COMMONPOINT-03: Also audit donor Gauss points directly to detect fine donor features
    gp4 = [(-1 / math.sqrt(3), -1 / math.sqrt(3)), (1 / math.sqrt(3), -1 / math.sqrt(3)),
           (1 / math.sqrt(3), 1 / math.sqrt(3)), (-1 / math.sqrt(3), 1 / math.sqrt(3))]
    dgp_pts = []
    dgp_dvals = []
    for conn in donor_quads.values():
        xy = np.array([donor_nodes[n] for n in conn], dtype=np.float64)
        dl = np.array([float(donor_d[n]) for n in conn], dtype=np.float64)
        for xi, eta in gp4:
            nv = 0.25 * np.array([(1 - xi) * (1 - eta), (1 + xi) * (1 - eta), (1 + xi) * (1 + eta), (1 - xi) * (1 + eta)])
            dgp_pts.append(nv.dot(xy))
            dgp_dvals.append(float(nv.dot(dl)))
    for conn in donor_tris.values():
        xy = np.array([donor_nodes[n] for n in conn], dtype=np.float64)
        dl = np.array([float(donor_d[n]) for n in conn], dtype=np.float64)
        dgp_pts.append(np.mean(xy, axis=0))
        dgp_dvals.append(float(np.mean(dl)))

    dgp_pts_arr = np.array(dgp_pts, dtype=np.float64)
    dgp_dvals_arr = np.array(dgp_dvals, dtype=np.float64)
    r_at_dgp, ok_dgp = sl._eval_fe_field_at_points(recv_nodes, recv_quads, recv_tris, recv_lb, dgp_pts_arr)
    diff_dgp = (r_at_dgp - dgp_dvals_arr)[ok_dgp & np.isfinite(r_at_dgp)]
    dgp_min = float(np.min(diff_dgp)) if len(diff_dgp) else 0.0
    dgp_viol = int(np.sum(diff_dgp < -tol)) if len(diff_dgp) else 0
    dgp_unmatched = int(np.sum(~ok_dgp))

    recv_lb_vals = [float(v) for v in recv_lb.values()]
    raw_recv_lb_exact_0_1 = all(math.isfinite(v) and 0.0 <= v <= 1.0 for v in recv_lb_vals)
    overall_min_all = min(cp["overall_min_diff_recv_minus_donor"], dgp_min)
    total_unmatched = (
        cp["donor_nodes"]["n_out_of_domain"]
        + cp["receiver_nodes"]["n_out_of_domain"]
        + cp["receiver_gauss_points"]["n_out_of_domain"]
        + cp["wake_interior_samples"]["n_out_of_domain"]
        + dgp_unmatched
    )
    sampled_irrev_pass = (overall_min_all >= -tol) and (total_unmatched == 0)

    return {
        "donor_provenance": {
            "step": int(donor_step),
            "increment": int(donor_inc),
            "state_sha256": str(donor_state_sha256),
            "actual_u2_mm": float(donor_u2_mm),
            "actual_rf2_kN": float(donor_rf2_kN),
        },
        "field_initialization_classification_N2_TRANSFER_01": {
            "mechanical_displacement_u": "AUDITED_DIAGNOSTIC_ONLY; receiver Step-1-Hold solves coupled equilibrium from zero-strain reference under exact donor u2 BC (Abaqus static TYPE=SOLUTION does not inject arbitrary nodal displacement IC).",
            "nodal_damage_lower_bound_lb": "TRANSFERRED_AUTHENTIC_U3_TO_U5_SVARS1_WITHOUT_CLIPPING (upper bound ub = 1.0).",
            "gauss_point_history_H": "TRANSFERRED_VIA_QUALIFIED_PKG297_R2_ISOPARAMETRIC_GP_OPERATOR_INTO_U11_U13_SVARS.",
            "signed_multiplier_lam": "RESET_ALGORITHMIC_VARIABLE_TO_ZERO (recomputed by coupled Step-1-Hold equilibrium; NOT interpolated as physical history).",
        },
        "receiver_lb_exact_0_1": raw_recv_lb_exact_0_1,
        "gp_transfer_audit": gp_transfer_audit,
        "common_point_sampled_audit_L0_COMMONPOINT_01_03": {
            "audit_scope_qualification": "Finite-sample numerical verification across donor nodes, receiver nodes, donor GPs, receiver GPs, and wake interior quadrature points; NOT an analytical proof of continuous pointwise dominance everywhere.",
            "area_estimation_qualification": "Quadrature/sampling estimate weighted by element integration-point/sub-cell areas.",
            "base_audit": cp,
            "donor_gauss_points": {
                "n_points": int(len(diff_dgp)),
                "n_out_of_domain": dgp_unmatched,
                "min_diff_recv_minus_donor": dgp_min,
                "violation_count_below_neg_tol": dgp_viol,
            },
            "total_unmatched_points": total_unmatched,
            "overall_min_diff_all_sets": float(overall_min_all),
            "sampled_irreversibility_pass": bool(sampled_irrev_pass),
        },
        "n2_transfer_gate_pass": bool(raw_recv_lb_exact_0_1 and sampled_irrev_pass),
    }
