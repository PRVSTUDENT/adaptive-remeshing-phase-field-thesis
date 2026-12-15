#!/bin/bash
# Probe4: full pivot_root mini-rootfs approach for verbatim /scratchtemp paths in WSL.
# Build minimal rootfs: bind system dirs read-only into newroot, tmpfs scratchtemp, chroot in.
set -x
unshare -rm bash -c '
  ROOT=/mnt/newrootdir
  mkdir -p /mnt/rootfs
  mount -t tmpfs tmpfs /mnt/rootfs || exit 41
  mkdir -p /mnt/rootfs/{bin,usr,lib,lib64,etc,proc,dev,tmp,run,var,home,scratchtemp,scratch9}
  for d in bin usr lib lib64 etc dev; do mount --bind /$d /mnt/rootfs/$d 2>&1 || echo "BIND-$d-FAIL"; done
  mount -t tmpfs tmpfs /mnt/rootfs/scratchtemp || exit 42
  mount -t tmpfs tmpfs /mnt/rootfs/scratch9 || exit 43
  mount -t proc proc /mnt/rootfs/proc 2>&1 || echo PROCFAIL
  mount -t tmpfs tmpfs /mnt/rootfs/tmp || exit 44
  mkdir -p /mnt/rootfs/scratchtemp/pr21vyci/runs/mode1_325_prosp/p1_final_runtime
  mkdir -p /mnt/rootfs/home/pruth_ubuntu/.config/adaptive-remeshing 2>/dev/null || mkdir -p /mnt/rootfs/home/pruth_ubuntu/.config/adaptive-remeshing
  echo ROOTFS_READY
  chroot /mnt/rootfs /bin/bash -c "ls -ld / /scratchtemp/pr21vyci; python3 --version; mkdir -p /scratchtemp/pr21vyci/runs/mode1_325_prosp/p1_final_runtime && echo CHROOT_SCRATCH_OK; python3 -c \"import pathlib; p=pathlib.Path(\\\"/scratchtemp/pr21vyci/x.txt\\\"); p.parent.mkdir(parents=True, exist_ok=True); p.write_text(\\\"hi\\\"); print(p.read_text())\""
  echo "chroot_rc=$?"
'
echo "probe4_rc=$?"
