"""Agent3 probe: can verbatim preflight/PBS run under WSL2 unshare+tmpfs mock FS?"""
import subprocess, sys, pathlib, os, json, hashlib, tempfile, shutil

REPO = pathlib.Path(r"D:\Master thesis\Adaptive remeshing")
SCRATCH = pathlib.Path(os.environ.get("COMMANDCODE_SCRATCHPAD", "")) / "probe_env"
SCRATCH.mkdir(parents=True, exist_ok=True)

def run(cmd, timeout=120):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return r.returncode, (r.stdout or "")[-2000:], (r.stderr or "")[-2000:]

# 1) WSL unshare + tmpfs at /scratchtemp + preflight import + mode600 stat
inner = (
    "mount -t tmpfs tmpfs /mnt && "
    "mkdir -p /mnt/pr && cp -r /mnt/pr /scratchtemp 2>/dev/null; "
    "echo UNSHARE_TMPFS_PROBE; "
    "python3 -c 'import os,pathlib,tempfile,stat; p=pathlib.Path(tempfile.mktemp(dir=\"/mnt\")); p.write_text(\"x\"); os.chmod(p,0o600); print(oct(p.stat().st_mode & 0o777))'"
)
rc, out, err = run(["bash", "-c", f"unshare -rm bash -c '{inner}'"], 60)
print("unshare:", rc, out.strip()[-500:], err.strip()[-500:])

# 2) Git Bash present + version
rc, out, err = run([r"C:\Program Files\Git\bin\bash.exe", "-c", "bash --version | head -1; python3 --version 2>&1 | head -1; command -v python3 || echo NO_PY3_IN_GITBASH"], 60)
print("gitbash:", rc, out.strip()[-600:], err.strip()[-300:])

# 3) Check preflight's linux-only assumptions that would break on Windows python
#    (Path.home()/.config mode 0o777 check, bash -n, sendmail which)
print("winpy stat mode&0o777 sample:")
p = SCRATCH / "probe600.txt"; p.write_text("x")
print("  ", oct(p.stat().st_mode & 0o777))
print("home:", pathlib.Path.home())

# 4) Confirm our sandbox plan hashes (production before)
for rel in ["scripts/hpc/Invoke-Mode1Execution.ps1", "scripts/hpc/Submit-Mode1Batch.ps1",
            "scripts/hpc/mode1_execution_gate.py", "scripts/hpc/preflight_package49_authorization.py",
            "scripts/hpc/Invoke-Mode1Engine.ps1", ".agents/scripts/Invoke-GuardedSsh.ps1",
            ".agents/qsub-safety-gate.ps1",
            "project_coordination/MODE1_EXECUTION_LEDGER.json",
            "project_coordination/MODE1_BATCH_SUBMISSIONS.json"]:
    f = REPO / rel
    print(rel, hashlib.sha256(f.read_bytes()).hexdigest().upper() if f.exists() else "MISSING")
