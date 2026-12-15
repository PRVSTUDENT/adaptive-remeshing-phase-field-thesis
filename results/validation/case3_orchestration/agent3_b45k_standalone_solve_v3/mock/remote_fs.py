#!/usr/bin/env python3
"""Agent3 mock remote FS executor (runs INSIDE WSL2, chrooted; see chroot_enter.sh).

Implements the remote side of the guarded-SSH boundary with VERBATIM remote semantics:
  mode=upload : copy bytes from drvfs source (A3_WSL_SRC) to chroot scratch path
                (with optional fault corruption), count upload.
  mode=cmd    : read exact remote command string from A3_WSL_CMD_FILE, execute it with
                bash -c semantics INSIDE the chroot (real python3/hashlib, real mv/cp,
                PATH shims in /work/shims for qstat/module/ifort/sendmail/curl/qsub).
                qsub shim counts BEFORE returning a fake PBS id; the harness then runs
                the staged PBS body separately as the compute-node simulation.
State (counts + ordered sha256-chained log entries) persists in A3_STATE_DIR/state.json.
Faults (A3_FAULT_JSON): fail_upload_substr, corrupt_upload_substr, fail_rename,
corrupt_postrename_substr, misroute_shared, fail_qstat.
NEVER contacts any network or scheduler: qsub/qstat/sendmail/curl are local shims.
"""
import hashlib
import json
import os
import pathlib
import subprocess
import sys

STATE_DIR = pathlib.Path(os.environ.get("A3_STATE_DIR", "/work/state"))
try:
    FAULT = json.loads(os.environ.get("A3_FAULT_JSON", "{}") or "{}")
except Exception:
    FAULT = {}
RUN_DIR = "/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1"
SHARED_DIR = "/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1"


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest().upper()


def load_state():
    p = STATE_DIR / "state.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {"qsub": 0, "uploads": 0, "cmds": [], "order": [], "log": [], "last_hash": "GENESIS"}


def save_state(s):
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = STATE_DIR / "state.json.tmp"
    tmp.write_text(json.dumps(s, indent=2), encoding="utf-8")
    os.replace(tmp, STATE_DIR / "state.json")


def note(s, ev, detail=""):
    entry = {"seq": len(s["log"]) + 1, "event": ev, "detail": detail[:400], "prev": s["last_hash"]}
    entry["hash"] = sha_bytes(json.dumps(entry, sort_keys=True).encode())
    s["last_hash"] = entry["hash"]
    s["log"].append(entry)
    s["order"].append(ev)


def chroot_path(remote):
    """Map a remote absolute path to its chroot-local path (identity inside chroot)."""
    return remote


def main():
    mode = os.environ.get("A3_WSL_MODE", "")
    s = load_state()
    if mode == "upload":
        src = os.environ["A3_WSL_SRC"]
        dst = os.environ["A3_WSL_DST"]
        s["uploads"] += 1
        if FAULT.get("fail_upload_substr") and FAULT["fail_upload_substr"] in dst:
            note(s, "upload_fail", dst)
            save_state(s)
            print("MOCK_UPLOAD_FAIL injected", file=sys.stderr)
            return 9
        data = pathlib.Path(src).read_bytes()
        if FAULT.get("corrupt_upload_substr") and FAULT["corrupt_upload_substr"] in dst:
            data += b"CORRUPTED-IN-TRANSIT"
        dest = pathlib.Path(dst)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        note(s, "upload", f"{dst} sha256={sha_bytes(data)} bytes={len(data)}")
        save_state(s)
        print("GUARDED_UPLOAD_COMPLETE")
        return 0

    if mode == "cmd":
        cmd = pathlib.Path(os.environ["A3_WSL_CMD_FILE"]).read_text(encoding="utf-8", errors="replace")
        # Persist per-invoke chroot FS snapshot pointer: tmpfs dies on namespace exit,
        # so record the command + a hash-chain entry; file effects inside the temp
        # rootfs are reconstructed by the harness prestage/compute steps.
        s["cmds"].append(cmd[:600])
        note(s, "cmd", cmd[:300])
        # Fault: misroute private root reads to shared-wrong root (B03 negative control).
        exec_cmd = cmd
        if FAULT.get("misroute_shared") and "mode1_c3_b45k_riks_prep_v1" in exec_cmd:
            exec_cmd = exec_cmd.replace(
                "mode1_c3_b45k_riks_prep_v1", "mode1_c3_b45k_riks_prep_v1_sharedWRONG")
            note(s, "misroute_applied", exec_cmd[:200])
        env = dict(os.environ)
        env["PATH"] = "/work/shims:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
        env["HOME"] = "/home/pruth_ubuntu"
        # qstat failure fault for preflight-fail case: qstat shim checks A3_FAULT_QSTAT env.
        env["A3_FAULT_QSTAT"] = "1" if FAULT.get("fail_qstat") else "0"
        env["A3_STATE_DIR"] = str(STATE_DIR)
        env["NOTIFICATION_MOCK_TELEGRAM"] = "1"
        if exec_cmd.strip().startswith("qsub"):
            # Count BEFORE compute simulation (patched-client side-effect ordering proof).
            s["qsub"] += 1
            note(s, "QSUB", exec_cmd[:200])
            save_state(s)
            print("9999991.mmaster02")
            return 0
        if FAULT.get("fail_rename") and exec_cmd.strip().startswith("mv "):
            save_state(s)
            print("MOCK_RENAME_FAIL injected", file=sys.stderr)
            return 9
        r = subprocess.run(["bash", "-c", exec_cmd], capture_output=True, text=True,
                           timeout=180, env=env, cwd="/")
        sys.stdout.write(r.stdout or "")
        sys.stderr.write(r.stderr or "")
        # Post-rename corruption fault: after a successful mv whose dest matches, corrupt dest.
        if r.returncode == 0 and FAULT.get("corrupt_postrename_substr"):
            parts = exec_cmd.strip().split()
            if len(parts) >= 3 and parts[0] == "mv":
                dst = parts[2]
                if FAULT["corrupt_postrename_substr"] in dst and pathlib.Path(dst).is_file():
                    pathlib.Path(dst).write_bytes(pathlib.Path(dst).read_bytes() + b"POSTRENAME-CORRUPT")
                    note(s, "mv_corrupt_postrename", dst)
        save_state(s)
        return r.returncode

    print("remote_fs: unknown mode", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
