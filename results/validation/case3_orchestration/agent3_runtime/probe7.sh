#!/bin/bash
# Probe7: rbind /dev (no mknod needed) + full preflight smoke inside chroot.
set -x
unshare -rmpf bash -c '
  R=/tmp/a3rf7
  mkdir -p $R || exit 71
  mount -t tmpfs tmpfs $R || exit 72
  for d in bin usr lib lib64 etc var run home mnt dev proc tmp scratchtemp scratch9 work; do mkdir -p $R/$d; done
  for d in bin usr lib lib64 etc dev; do mount --rbind /$d $R/$d 2>&1 || echo RBINDFAIL-$d; done
  mount -t proc proc $R/proc 2>&1 || echo PROCFAIL
  mount -t tmpfs tmpfs $R/scratchtemp || exit 73
  mount -t tmpfs tmpfs $R/scratch9 || exit 74
  mount -t tmpfs tmpfs $R/tmp || exit 75
  echo ROOTFS7_READY
  chroot $R /bin/bash -c "python3 --version && cat /dev/null && echo DEVNULL_OK && mkdir -p /scratchtemp/pr21vyci/runs && echo SCRATCH_OK && python3 -c \"import os,pathlib,tempfile; p=pathlib.Path(tempfile.mkdtemp(dir=\\\"/tmp\\\"))/\\\"f\\\"; p.write_text(\\\"x\\\"); os.chmod(p,0o600); print(\\\"MODE\\\", oct(p.stat().st_mode & 0o777))\""
  echo "chroot7_rc=$?"
'
echo "probe7_rc=$?"
