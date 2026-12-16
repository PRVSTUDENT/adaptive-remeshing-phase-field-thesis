#!/usr/bin/env python3
"""Harvest 1429275.mmaster02 G0 R1 Stage-1 DC evidence, audit G0-R1-L02, and record V3 receipt."""
from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parents[3]
EV_DIR = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2/native_g0_r1_1429275_dc_evidence"
GUARDED_SSH = REPO_ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"
DC_MAN = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_hanging_patch_q1/dc/M1_EXP5R1_PATCH_EQ_Q1_DC_MANIFEST.json"
GATE_PY = REPO_ROOT / "scripts/hpc/mode1_execution_gate.py"


def main() -> int:
    EV_DIR.mkdir(parents=True, exist_ok=True)
    remote_py = (
        "import base64, json, subprocess\n"
        "rdir = '/scratchtemp/pr21vyci/runs/mode1_exp5r1_patch_eq_q1_dc'\n"
        "adir = rdir + '/attempts/pk_exp5r1_patch_eq_q1_dc_1429275.mmaster02'\n"
        "files = {\n"
        "  'G0_EXP5_DATACHECK_RECEIPT.json': rdir + '/G0_EXP5_DATACHECK_RECEIPT.json',\n"
        "  'PK_EXP5R1_PATCH_EQ_Q1_DC_exec_record.json': rdir + '/PK_EXP5R1_PATCH_EQ_Q1_DC_exec_record.json',\n"
        "  'submit_PK_EXP5R1_PATCH_EQ_Q1_DC.log': rdir + '/submit_PK_EXP5R1_PATCH_EQ_Q1_DC.log',\n"
        "  'PK_EXP5R1_PATCH_EQ_Q1_DC.dat': adir + '/PK_EXP5R1_PATCH_EQ_Q1_DC.dat',\n"
        "  'PK_EXP5R1_PATCH_EQ_Q1_DC.msg': adir + '/PK_EXP5R1_PATCH_EQ_Q1_DC.msg',\n"
        "  'PK_EXP5R1_PATCH_EQ_Q1_DC_stdout.log': adir + '/PK_EXP5R1_PATCH_EQ_Q1_DC_stdout.log',\n"
        "}\n"
        "out = {k: base64.b64encode(open(p, 'rb').read()).decode('ascii') for k, p in files.items()}\n"
        "q = subprocess.run(['qstat', '-xf', '1429275.mmaster02'], stdout=subprocess.PIPE, stderr=subprocess.PIPE)\n"
        "out['qstat_xf_1429275.txt'] = base64.b64encode(q.stdout).decode('ascii')\n"
        "print('BEGIN_DC_BUNDLE')\n"
        "print(json.dumps(out))\n"
        "print('END_DC_BUNDLE')\n"
    )
    b64 = base64.b64encode(remote_py.encode("utf-8")).decode("ascii")
    r = subprocess.run(
        [
            "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-File", str(GUARDED_SSH),
            "-RemoteCommand", f"python3 -c 'import base64; exec(base64.b64decode(\\\"{b64}\\\"))'",
        ],
        capture_output=True, text=True, check=True,
    )
    txt = r.stdout + "\n" + r.stderr
    m = re.search(r"BEGIN_DC_BUNDLE\r?\n(.*?)\r?\nEND_DC_BUNDLE", txt, re.S)
    assert m, txt[:600]
    bundle = json.loads(m.group(1))
    hashes = {}
    for k, v in bundle.items():
        raw = base64.b64decode(v)
        (EV_DIR / k).write_bytes(raw)
        hashes[k] = hashlib.sha256(raw).hexdigest().upper()
        print(f"{k}: {len(raw)} B SHA256={hashes[k]}")

    # Build qstat_xf_1429275.json
    qtxt = (EV_DIR / "qstat_xf_1429275.txt").read_text(encoding="utf-8")
    qtxt_joined = re.sub(r"\r?\n\t", "", qtxt)
    qobj = {"Job_Id": "1429275.mmaster02", "pbs_job_id": "1429275.mmaster02"}
    for ln in qtxt_joined.splitlines():
        if "=" in ln:
            k, v = ln.split("=", 1)
            k, v = k.strip(), v.strip()
            if k in ("Job_Name", "job_state", "Output_Path", "queue", "exec_host",
                     "resources_used.walltime", "resources_used.cput", "resources_used.mem"):
                qobj[k] = v
            elif k == "Exit_status":
                qobj[k] = int(v)
    qjson_p = EV_DIR / "qstat_xf_1429275.json"
    qjson_p.write_text(json.dumps(qobj, indent=2) + "\n", encoding="utf-8")

    # Explicit G0-R1-L02 audit BEFORE recording V3 terminal outcome
    dat_txt = (EV_DIR / "PK_EXP5R1_PATCH_EQ_Q1_DC.dat").read_text(encoding="utf-8", errors="replace")
    msg_txt = (EV_DIR / "PK_EXP5R1_PATCH_EQ_Q1_DC.msg").read_text(encoding="utf-8", errors="replace")
    slog_txt = (EV_DIR / "submit_PK_EXP5R1_PATCH_EQ_Q1_DC.log").read_text(encoding="utf-8", errors="replace")
    guard_rcpt = json.loads((EV_DIR / "G0_EXP5_DATACHECK_RECEIPT.json").read_text(encoding="utf-8"))

    warnings = [ln.strip() for ln in dat_txt.splitlines() if "***WARNING" in ln or "NOT ACTIVE" in ln]
    has_ur3_warn = any("UR3" in w for w in warnings)
    has_nrp_dof1_warn = any("999999" in w or "DEGREE OF FREEDOM 1 IS NOT ACTIVE" in w for w in warnings)
    has_forrtl = "forrtl:" in msg_txt or "forrtl:" in slog_txt
    obs_auth = "A6-EXP_V1: obstacle authenticated, nnode=      18 nelem=      10" in msg_txt
    dc_complete = "ANALYSIS DATACHECK COMPLETE" in dat_txt and "***ERROR" not in dat_txt

    audit = {
        "schema": "G0_R1_STAGE1_L02_AUDIT_V1",
        "pbs_job_id": "1429275.mmaster02",
        "job_name": "PK_EXP5R1_PATCH_EQ_Q1_DC",
        "exit_status": qobj.get("Exit_status"),
        "job_state": qobj.get("job_state"),
        "dc_guard_receipt_passed": guard_rcpt.get("passed"),
        "dc_complete_banner": dc_complete,
        "obstacle_authenticated_in_msg": obs_auth,
        "forrtl_error_absent": not has_forrtl,
        "ur3_warning_absent": not has_ur3_warn,
        "nrp_dof1_warning_absent": not has_nrp_dof1_warn,
        "dat_warnings_inventory": warnings,
        "all_g0_r1_l02_conditions_passed": bool(
            qobj.get("Exit_status") == 0
            and qobj.get("job_state") == "F"
            and guard_rcpt.get("passed") is True
            and dc_complete
            and obs_auth
            and (not has_forrtl)
            and (not has_ur3_warn)
            and (not has_nrp_dof1_warn)
        ),
        "artifact_sha256": hashes,
    }
    (EV_DIR / "G0_R1_STAGE1_1429275_AUDIT.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    print("=== G0-R1-L02 AUDIT ===")
    print(json.dumps(audit, indent=2))
    assert audit["all_g0_r1_l02_conditions_passed"], "G0-R1-L02 audit FAILED!"

    # Check notification evidence in submit log
    print("=== SUBMIT LOG ===")
    print(slog_txt)

    # Record authenticated R1-specific V3 terminal receipt via production mode1_execution_gate.py
    # First check if submit_PK_EXP5R1_PATCH_EQ_Q1_DC.log contains job_id + job + COMPLETED
    notif_p = EV_DIR / "submit_PK_EXP5R1_PATCH_EQ_Q1_DC.log"
    rcpt_out = REPO_ROOT / "project_coordination/g0_stage1_terminal_receipt.json"
    sys.path.insert(0, str(REPO_ROOT / "scripts/hpc"))
    import mode1_execution_gate as gate  # noqa: E402
    rec = gate.record_g0_stage1_outcome(
        DC_MAN,
        pbs_job_id="1429275.mmaster02",
        exit_status=0,
        dat_path=EV_DIR / "PK_EXP5R1_PATCH_EQ_Q1_DC.dat",
        scheduler_terminal_path=qjson_p,
        exec_record_path=EV_DIR / "PK_EXP5R1_PATCH_EQ_Q1_DC_exec_record.json",
        notification_evidence_path=notif_p,
        dc_guard_receipt_path=EV_DIR / "G0_EXP5_DATACHECK_RECEIPT.json",
        receipt_out_path=rcpt_out,
        root=REPO_ROOT,
    )
    print("=== RECORDED V3 RECEIPT ===")
    print(json.dumps(rec, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
