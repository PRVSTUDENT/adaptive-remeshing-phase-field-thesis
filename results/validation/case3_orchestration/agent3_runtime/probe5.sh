#!/bin/bash
# Probe5: mkdir under /tmp then tmpfs mount + bind scratchtemp via symlink-free approach:
# mount tmpfs on /tmp/rootfs, create dirs, then `mount --bind` rootfs onto / via pivot_root is complex.
# Simpler: test whether / can be overmounted: mount tmpfs on /tmp/newroot, bind-mount / onto newroot, mkdir scratchtemp inside newroot bind, chroot.
set -x
unshare -rm bash -c '
  mkdir -p /tmp/a3rootfs || exit 51
  mount -t tmpfs tmpfs /tmp/a3rootfs || { echo MOUNT_TMPFS_FAIL; exit 52; }
  echo TMPFS_ON_TMP_OK
  mkdir -p /tmp/a3rootfs/scratchtemp/pr21vyci
  echo "can mkdir inside tmpfs: $(ls -ld /tmp/a3rootfs/scratchtemp)"
  # Now the real question: can we make /scratchtemp visible? Try: bind-mount tmpfs dir onto a NEW dir under /tmp, then use chroot.
  mkdir -p /tmp/a3rootfs/rootfs
  mount -t tmpfs tmpfs /tmp/a3rootfs/rootfs || exit 53
  for d in bin usr lib lib64 etc dev proc tmp run var home mnt; do mkdir -p /tmp/a3rootfs/rootfs/$d; done
  mkdir -p /tmp/a3rootfs/rootfs/scratchtemp /tmp/a3rootfs/rootfs/scratch9
  for d in bin usr lib lib64 etc dev; do mount --bind /$d /tmp/a3rootfs/rootfs/$d 2>&1 || echo "BINDFAIL-$d"; done
  mount -t proc proc /tmp/a3rootfs/rootfs/proc 2>&1 || echo PROCFAIL2
  mount -t tmpfs tmpfs /tmp/a3rootfs/rootfs/scratchtemp || exit 54
  mount -t tmpfs tmpfs /tmp/a3rootfs/rootfs/scratch9 || exit 55
  echo ROOTFS_BUILT
  chroot /tmp/a3rootfs/rootfs /bin/bash -c "python3 --version && mkdir -p /scratchtemp/pr21vyci/runs && echo CHROOT_S_OK && ls -ld /scratchtemp/pr21vyci"
  echo "chroot_rc=$?"
'
echo "probe5_rc=$?"
