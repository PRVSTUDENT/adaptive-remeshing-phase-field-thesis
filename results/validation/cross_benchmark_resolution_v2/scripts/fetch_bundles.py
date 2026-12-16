# -*- coding: utf-8 -*-
"""Download gzipped forensic JSON bundles via Invoke-GuardedSsh.ps1 into conversation scratch."""
import base64
from pathlib import Path
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parents[4]
SCRATCH_DIR = Path(r"C:\Users\pruth\.gemini\antigravity-cli\brain\c68035a0-28a0-48d2-8d91-20afbb6718b2\scratch\extracted_bundles")
SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
REMOTE_DIR = "/scratchtemp/pr21vyci/runs/mode1_case1_l1_c01_remesh/deep_forensics_v2"
SSH_PS1 = REPO_ROOT / ".agents" / "scripts" / "Invoke-GuardedSsh.ps1"


def run_ssh(cmd: str, timeout: int = 120) -> str:
    res = subprocess.run(
        [
            "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-File", str(SSH_PS1),
            "-TimeoutSeconds", str(timeout),
            "-RemoteCommand", cmd,
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return res.stdout.strip()


def fetch_file(fname: str, chunk_mb: int = 3) -> Path:
    prefix = fname.split(".")[0] + "_part_"
    chunk_bytes = chunk_mb * 1024 * 1024
    run_ssh(f"mkdir -p {REMOTE_DIR}/chunks && rm -f {REMOTE_DIR}/chunks/{prefix}*") if False else None
    run_ssh(f"mkdir -p {REMOTE_DIR}/chunks")
    run_ssh(f"rm -f {REMOTE_DIR}/chunks/{prefix}*")
    run_ssh(f"split -b {chunk_bytes} {REMOTE_DIR}/{fname} {REMOTE_DIR}/chunks/{prefix}")
    parts = [p.strip() for p in run_ssh(f"ls -1 {REMOTE_DIR}/chunks").splitlines() if p.strip().startswith(prefix)]
    parts.sort()
    raw = bytearray()
    for pt in parts:
        b64 = run_ssh(f"base64 -w 0 {REMOTE_DIR}/chunks/{pt}", timeout=120)
        b64_clean = "".join(ln.strip() for ln in b64.splitlines() if ln.strip())
        raw.extend(base64.b64decode(b64_clean))
        print(f"  {fname} [{pt}]: {len(raw)} bytes total")
    dst = SCRATCH_DIR / fname
    dst.write_bytes(bytes(raw))
    return dst


def main():
    for fn in ("case1_bundle.json.gz", "case2_bundle.json.gz", "case4_bundle.json.gz"):
        p = fetch_file(fn, chunk_mb=4)
        print(f"SAVED {p} ({p.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
