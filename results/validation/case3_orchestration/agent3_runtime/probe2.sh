#!/bin/bash
# Agent3 probe2: WSL unshare+tmpfs scratch mount viability (run via: bash probe2.sh)
set -x
unshare -rm bash -c '
  mount -t tmpfs tmpfs /mnt || exit 31
  mkdir -p /mnt/scratchtemp/pr21vyci/runs
  mount --bind /mnt/scratchtemp /scratchtemp 2>&1 || echo "BIND_SCRATCHTEMP_FAILED (expected if parent missing)"
  ls -ld /scratchtemp 2>&1
  if mkdir -p /scratchtemp/pr21vyci 2>/dev/null; then echo SCRATCHTEMP_MKDIR_OK; else echo SCRATCHTEMP_MKDIR_FAIL; fi
  python3 - <<PYEOF
import os, pathlib, tempfile
p = pathlib.Path(tempfile.mktemp(dir="/mnt"))
p.write_text("x")
os.chmod(p, 0o600)
print("MODE600_STAT_OK", oct(p.stat().st_mode & 0o777))
print("PYOK", os.sys.version.split()[0])
PYEOF
  for x in python3 bash curl sendmail qstat module ifort abaqus; do command -v "$x" >/dev/null 2>&1 && echo "HAVE-$x" || echo "MISS-$x"; done
'
echo "unshare_rc=$?"
