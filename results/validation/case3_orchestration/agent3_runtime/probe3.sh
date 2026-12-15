#!/bin/bash
# Probe3: can we create /scratchtemp mountpoint inside userns+mountns?
# Techniques: (a) mount tmpfs over / then mkdir; (b) chroot-like pivot; (c) bind over /mnt/scratchtemp then symlink tricks.
set -x
unshare -rm bash -c '
  echo "--- technique A: tmpfs over /mnt, bind to /mnt/scratchtemp, then test Path semantics"
  mount -t tmpfs tmpfs /mnt && mkdir -p /mnt/scratchtemp/pr21vyci/runs && echo A_MNT_OK
  ls -ld /mnt/scratchtemp
  echo "--- technique B: overlay on / via tmpfs root pivot (may break binary access)"
  mkdir -p /mnt/newroot
  echo "skip-root-pivot (risky)"
  echo "--- technique C: does /scratchtemp exist via /mnt symlink target trick with chroot?"
  mkdir -p /mnt/rootfs
  echo C_SKIP
'
echo "probe3_rc=$?"
# Simpler question: what does Windows python see for /scratchtemp/... paths? (drive-relative?)
python3 -c "import pathlib; print(pathlib.PurePosixPath('/scratchtemp/pr21vyci/x')); print(pathlib.Path('/scratchtemp/pr21vyci/x'))" 2>&1 | head -5
