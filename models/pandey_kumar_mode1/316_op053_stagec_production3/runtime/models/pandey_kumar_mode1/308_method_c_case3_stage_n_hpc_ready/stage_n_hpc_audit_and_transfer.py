# -*- coding: utf-8 -*-
"""
stage_n_hpc_audit_and_transfer.py (Package 308 — Cross-Platform Linux HPC + Windows)
====================================================================================
Standalone cross-platform gate for TU Bergakademie Freiberg HPC Stage N1 & N2 runs:
  - Enforces N0-DATACHECK-01 (fresh DAT + MSG, exact ANALYSIS DATACHECK COMPLETE,
    zero ***ERROR, zero positive fatal error counts, zero user-subroutine termination,
    exact current-job stdout completion marker);
  - Enforces N0-LICENSE-01 (rejects SolidSQUAD / unverified localhost 9999 tokens;
    accepts TU Bergakademie Freiberg / Dassault Systemes Academic HPC attribution);
  - Enforces N1-RAW-BOUNDS-01 & N1-ENDPOINT-01 (exact raw [0.0, 1.0] donor gate for N2,
    rejecting K2, clipped donors, tampered .npz hashes, or missed 0.0575 mm target);
  - Zero Windows-only imports (ctypes.windll / tasklist never invoked on Linux).
"""

from __future__ import division, print_function

import argparse
import hashlib
import json
import os
import re
import sys


def compute_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(blk)
    return h.hexdigest().upper()


def verify_hpc_license_attribution(msg_path, stdout_path=None, authorized_orgs=None):
    if authorized_orgs is None:
        authorized_orgs = (
            "TU Bergakademie Freiberg",
            "Bergakademie",
            "Technische Universitaet Bergakademie Freiberg",
            "Dassault Systemes Academic",
        )
    reasons = []
    header = None
    server = None
    if not msg_path or not os.path.isfile(msg_path):
        reasons.append("Missing MSG file for license attribution check")
    else:
        txt = open(msg_path, "r", encoding="utf-8", errors="replace").read(4096)
        m = re.search(r"For use by\s+(.+)", txt)
        if not m:
            reasons.append("Missing 'For use by ...' license attribution in MSG")
        else:
            header = m.group(1).strip()
            if "solidsquad" in header.lower():
                reasons.append("Unauthorized attribution in MSG header: '%s'" % header)
            elif not any(org.lower() in header.lower() for org in authorized_orgs):
                reasons.append("Unverified organization in MSG header: '%s'" % header)
    if stdout_path and os.path.isfile(stdout_path):
        stxt = open(stdout_path, "r", encoding="utf-8", errors="replace").read(4096)
        ms = re.search(r"from Flexnet server\s+(\S+)", stxt, re.I)
        if ms:
            server = ms.group(1).strip().rstrip(".")
            if server.lower() == "localhost" and "out of 9999" in stxt.lower():
                reasons.append("Unverified localhost FlexNet server with 9999 tokens")
    return {
        "licensed_execution_authorized": len(reasons) == 0,
        "code": "PASS" if len(reasons) == 0 else "N0_LICENSE_01_BLOCKED",
        "observed_msg_header": header,
        "observed_flexnet_server": server,
        "reasons": reasons,
    }


def verify_hpc_datacheck_strict(dc_job, dc_dat_path, dc_msg_path, dc_stdout_path):
    reasons = []
    if not dc_stdout_path or not os.path.isfile(dc_stdout_path):
        reasons.append("Missing wrapper stdout: %s" % dc_stdout_path)
    else:
        out = open(dc_stdout_path, "r", encoding="utf-8", errors="replace").read()
        out_l = out.lower()
        for bad in ("abaqus error", "problem during linking", "problem during compilation", "exited with error", "aborted with system error", "fatal error"):
            if bad in out_l:
                reasons.append("stdout contains failure marker '%s'" % bad)
        if not re.search(r"Abaqus\s+JOB\s+" + re.escape(dc_job) + r"\s+COMPLETED\b", out):
            reasons.append("stdout missing exact 'Abaqus JOB %s COMPLETED'" % dc_job)

    if not dc_dat_path or not os.path.isfile(dc_dat_path) or os.path.getsize(dc_dat_path) <= 0:
        reasons.append("Missing or empty DAT: %s" % dc_dat_path)
    else:
        dat_txt = open(dc_dat_path, "r", encoding="utf-8", errors="replace").read()
        if "ANALYSIS DATACHECK COMPLETE" not in dat_txt.upper():
            reasons.append("DAT missing exact 'ANALYSIS DATACHECK COMPLETE'")
        if "***ERROR" in dat_txt:
            reasons.append("DAT contains '***ERROR'")
        for pat in (r"WITH\s+(\d+)\s+FATAL\s+ERROR", r"WITH\s+(\d+)\s+ERROR\s+MESSAGES"):
            for m in re.finditer(pat, dat_txt, re.I):
                if int(m.group(1)) > 0:
                    reasons.append("DAT reports positive error count (%s)" % m.group(0))

    if not dc_msg_path or not os.path.isfile(dc_msg_path) or os.path.getsize(dc_msg_path) <= 0:
        reasons.append("Missing or empty MSG: %s" % dc_msg_path)
    else:
        msg_txt = open(dc_msg_path, "r", encoding="utf-8", errors="replace").read()
        if "***ERROR" in msg_txt:
            reasons.append("MSG contains '***ERROR'")
        if "terminated from a user subroutine" in msg_txt.lower():
            reasons.append("MSG reports user-subroutine termination")
        if re.search(r"^\s*ERROR:", msg_txt, re.M):
            reasons.append("MSG contains explicit 'ERROR:' line")

    lic = verify_hpc_license_attribution(dc_msg_path, dc_stdout_path)
    if not lic["licensed_execution_authorized"]:
        reasons.extend(lic["reasons"])

    return {
        "passed": len(reasons) == 0,
        "dc_job": dc_job,
        "license_check": lic,
        "reasons": reasons,
    }


def check_n2_donor_gate_cross_platform(n1_json_path):
    import numpy as np
    reasons = []
    if not n1_json_path or not os.path.isfile(n1_json_path):
        return {"eligible": False, "reasons": ["Missing N1 audit JSON: %s" % n1_json_path]}
    data = json.load(open(n1_json_path, "r", encoding="utf-8"))
    src = str(data.get("donor_source_class", "")).strip()
    if "K2" in src.upper() or src != "STAGE_N1_CONSTRAINED_AUTHENTIC":
        reasons.append("Unauthorized donor_source_class=%r" % src)
    elig = data.get("donor_eligibility_N1_ENDPOINT_AND_RAW_BOUNDS") or {}
    if elig.get("n2_authorized_exact_raw") is not True:
        reasons.append("n2_authorized_exact_raw is not True")
    if elig.get("exact_raw_0_1_admissible") is not True:
        reasons.append("exact_raw_0_1_admissible is not True")
    if elig.get("n1_endpoint_pass") is not True:
        reasons.append("n1_endpoint_pass is not True")
    prov = data.get("provenance") or {}
    npz_p = prov.get("terminal_donor_state_npz")
    exp_sha = str(prov.get("terminal_donor_state_sha256") or "").strip().upper()
    if not npz_p or not os.path.isfile(npz_p):
        reasons.append("Missing terminal_donor_state_npz: %r" % npz_p)
    else:
        act_sha = compute_sha256(npz_p)
        if not exp_sha or act_sha != exp_sha:
            reasons.append("terminal_donor_state_npz SHA-256 mismatch")
        else:
            d_arr = np.asarray(np.load(npz_p)["d_term"], dtype=np.float64)
            if d_arr.size == 0 or not np.all(np.isfinite(d_arr)):
                reasons.append("Non-finite or empty d_term")
            elif float(np.min(d_arr)) < 0.0 or float(np.max(d_arr)) > 1.0:
                reasons.append("N1-RAW-BOUNDS-01 violation in .npz")
            elif float(np.max(d_arr)) < 0.5:
                reasons.append("max(d_term) < 0.5 damage-driver threshold")
    return {"eligible": len(reasons) == 0, "reasons": reasons}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Package 308 cross-platform HPC Stage N1/N2 gate")
    ap.add_argument("--verify-datacheck", action="store_true")
    ap.add_argument("--dc-job", default=None)
    ap.add_argument("--dc-dat", default=None)
    ap.add_argument("--dc-msg", default=None)
    ap.add_argument("--dc-stdout", default=None)
    ap.add_argument("--out-json", default=None)
    ap.add_argument("--check-n2-donor-gate", default=None)
    args = ap.parse_args(argv)

    if args.verify_datacheck:
        res = verify_hpc_datacheck_strict(args.dc_job, args.dc_dat, args.dc_msg, args.dc_stdout)
        if args.out_json:
            with open(args.out_json, "w", encoding="utf-8") as fh:
                json.dump(res, fh, indent=2)
        print(json.dumps(res, indent=2))
        return 0 if res["passed"] else 66
    if args.check_n2_donor_gate:
        res = check_n2_donor_gate_cross_platform(args.check_n2_donor_gate)
        print(json.dumps(res, indent=2))
        return 0 if res["eligible"] else 67
    return 1


if __name__ == "__main__":
    sys.exit(main())
