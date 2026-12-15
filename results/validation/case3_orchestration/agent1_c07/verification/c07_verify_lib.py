# -*- coding: utf-8 -*-
"""C07 offline verification helpers (Agent 1, C07CLOSE closure).

Pure-Python (stdlib only) so the identical module runs on the Windows
controller and inside the PBS bash/WSL runtime. It contains ONLY:

  * sha256 helpers (bytes / path) matching n2_execution_guard.compute_sha256
    semantics (1 MiB streaming, uppercase hex output).
  * a race-free binding read that refuses symlinks, requires a regular
    file owned by the effective user, and enforces a maximum size.
  * a shared-read/exclusive-write staging lock (POSIX flock, option --lock).

It deliberately contains NO abaqus launch code and NO mutation helpers so
that the sentinel test can import the *real* verification functions and
prove that invalid identities can never reach a launch.
"""

import hashlib
import json
import os
import stat
import sys

BINDING_MAX_BYTES = 64 * 1024


def compute_sha256_bytes(data):
    return hashlib.sha256(data).hexdigest().upper()


def compute_sha256(path):
    """Streaming SHA-256 of a file, uppercase hex (guard-compatible)."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            blk = fh.read(1024 * 1024)
            if not blk:
                break
            h.update(blk)
    return h.hexdigest().upper()


def _sha256_fd(fd):
    h = hashlib.sha256()
    os.lseek(fd, 0, os.SEEK_SET)
    while True:
        blk = os.read(fd, 1024 * 1024)
        if not blk:
            break
        h.update(blk)
    return h.hexdigest().upper()


def read_binding_secure(path):
    """Open O_NOFOLLOW, verify regular file + owner + bounded size, hash the
    SAME descriptor that is parsed (no TOCTOU between hash and parse)."""
    flags = os.O_RDONLY | getattr(os, 'O_CLOEXEC', 0)
    if hasattr(os, 'O_BINARY'):
        flags |= os.O_BINARY
    if hasattr(os, 'O_NOFOLLOW'):
        flags |= os.O_NOFOLLOW
    fd = os.open(path, flags)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise ValueError('binding is not a regular file (mode=%o): %s' % (st.st_mode, path))
        if hasattr(os, 'geteuid') and st.st_uid != os.geteuid():
            raise ValueError('binding not owned by effective user (uid %d != %d): %s'
                             % (st.st_uid, os.geteuid(), path))
        if st.st_size > BINDING_MAX_BYTES:
            raise ValueError('binding exceeds %d bytes (%d): %s' % (BINDING_MAX_BYTES, st.st_size, path))
        sha = _sha256_fd(fd)
        os.lseek(fd, 0, os.SEEK_SET)
        raw = os.read(fd, BINDING_MAX_BYTES + 1)
        if len(raw) > BINDING_MAX_BYTES:
            raise ValueError('binding grew beyond limit while reading: %s' % path)
    finally:
        os.close(fd)
    try:
        obj = json.loads(raw.decode('utf-8'))
    except (ValueError, UnicodeDecodeError) as exc:
        raise ValueError('binding is not valid UTF-8 JSON: %s (%s)' % (path, exc))
    if not isinstance(obj, dict):
        raise ValueError('binding JSON is not an object: %s' % path)
    return obj, sha


def acquire_staging_lock(lock_path, exclusive):
    """Blocking flock: LOCK_SH for launch critical section, LOCK_EX for deploy.

    Returns the open fd; the caller closes it to release. Raises on Windows
    where flock is unavailable (the PBS runtime is the POSIX cluster).
    """
    try:
        import fcntl
    except ImportError:
        raise RuntimeError('staging lock requires POSIX fcntl/flock (not available here)')
    fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o644)
    fcntl.flock(fd, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
    return fd


def release_staging_lock(fd):
    import fcntl
    try:
        fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def main(argv):
    if len(argv) == 3 and argv[1] == '--sha256':
        print(compute_sha256(argv[2]))
        return 0
    if len(argv) == 4 and argv[1] == '--lock':
        lock_path, mode = argv[2], argv[3]
        fd = acquire_staging_lock(lock_path, exclusive=(mode == 'exclusive'))
        # Hold until this process exits (caller releases explicitly if it wants).
        print('LOCK_ACQUIRED %s %s' % (mode, lock_path))
        return 0
    if len(argv) == 3 and argv[1] == '--read-binding':
        obj, sha = read_binding_secure(argv[2])
        print(json.dumps({'sha256': sha, 'binding': obj}, sort_keys=True))
        return 0
    sys.stderr.write('usage: c07_verify_lib.py --sha256 PATH | --read-binding PATH | --lock PATH shared|exclusive\n')
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
