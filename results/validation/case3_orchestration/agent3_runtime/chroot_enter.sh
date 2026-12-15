#!/bin/bash
# Agent3 chroot entry helper. Invoked as:
#   wsl.exe -e bash /mnt/<sandbox>/chroot_enter.sh <inner-command...>
# Builds a throwaway rootfs (tmpfs) with rbind system dirs + tmpfs scratch dirs,
# seeds the P1 private root + notifications.env (mode 600) + PATH shims from
# /work/seed (drvfs bind), then chroots and execs the inner command.
# All mounts are namespace-private (unshare -rmpf); nothing persists after exit.
set -u
INNER=("$@")
if [ "${#INNER[@]}" -eq 0 ]; then echo "chroot_enter: no inner command" >&2; exit 2; fi
exec unshare -rmpf bash -s -- "${INNER[@]}" <<'EOS'
set -u
INNER_CMD=("$@")
R=/tmp/a3rf_live
mkdir -p "$R" || exit 71
mount -t tmpfs tmpfs "$R" || exit 72
for d in bin usr lib lib64 etc var run home mnt dev proc tmp scratchtemp scratch9 work; do mkdir -p "$R/$d"; done
for d in bin usr lib lib64 etc dev; do mount --rbind "/$d" "$R/$d" || { echo "RBINDFAIL-$d" >&2; exit 73; }; done
mount -t proc proc "$R/proc" || { echo PROCFAIL >&2; exit 74; }
mount -t tmpfs tmpfs "$R/scratchtemp" || exit 75
mount -t tmpfs tmpfs "$R/scratch9" || exit 76
mount -t tmpfs tmpfs "$R/tmp" || exit 77
# Seed work dir (shims, state, seed files) from drvfs sandbox work/ tree.
mount --bind /work "$R/work" 2>/dev/null || { echo "WORKBINDFAIL (seed via env dir instead)" >&2; }
# Notifications env with mode 600 (preflight hard-requires it).
mkdir -p "$R/home/pruth_ubuntu/.config/adaptive-remeshing"
printf 'TELEGRAM_BOT_TOKEN=agent3-mock-token\nTELEGRAM_CHAT_ID=agent3-mock-chat\nNOTIFY_EMAIL=agent3-mock@example.invalid\n' > "$R/home/pruth_ubuntu/.config/adaptive-remeshing/notifications.env"
chmod 600 "$R/home/pruth_ubuntu/.config/adaptive-remeshing/notifications.env"
# Private mock root per case (seeded by harness into /work/seed_private before entry).
mkdir -p "$R/scratchtemp/pr21vyci/runs/mode1_325_prosp/p1_final_runtime"
if [ -d "$R/work/seed_private" ]; then cp -a "$R/work/seed_private/." "$R/scratchtemp/pr21vyci/runs/mode1_325_prosp/p1_final_runtime/" 2>/dev/null || true; fi
exec chroot "$R" /bin/bash -c 'exec "$@"' _ "${INNER_CMD[@]}"
EOS
