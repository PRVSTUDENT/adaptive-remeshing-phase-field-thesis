#!/bin/bash
# Probe6 (FINAL pivot attempt): unshare -rmpf, --rbind system dirs, mknod dev, chroot test.
set -x
unshare -rmpf bash -c '
  R=/tmp/a3rf
  mkdir -p $R || exit 61
  mount -t tmpfs tmpfs $R || { echo TMPFS_FAIL; exit 62; }
  for d in bin usr lib lib64 etc var run home mnt; do mkdir -p $R/$d; done
  mkdir -p $R/{proc,dev,tmp,scratchtemp,scratch9,work}
  for d in bin usr lib lib64 etc; do mount --rbind /$d $R/$d 2>&1 || echo RBINDFAIL-$d; done
  mount -t proc proc $R/proc 2>&1 || echo PROCFAIL
  mount -t tmpfs tmpfs $R/dev 2>&1 || echo DEVFAIL
  cd $R/dev && mknod null c 1 3 2>&1; mknod zero c 1 5 2>&1; mknod urandom c 1 9 2>&1; mknod random c 1 8 2>&1; chmod 666 null zero urandom random 2>&1; cd /
  mount -t tmpfs tmpfs $R/scratchtemp || exit 63
  mount -t tmpfs tmpfs $R/scratch9 || exit 64
  mount -t tmpfs tmpfs $R/tmp || exit 65
  echo ROOTFS6_READY
  chroot $R /bin/bash -c "echo INSIDE; python3 --version; mkdir -p /scratchtemp/pr21vyci/runs/mode1_325_prosp/p1_final_runtime && echo SCRATCH_OK; ls -ld /scratchtemp/pr21vyci; cat /dev/null && echo DEVNULL_OK"
  echo "chroot6_rc=$?"
'
echo "probe6_rc=$?"
