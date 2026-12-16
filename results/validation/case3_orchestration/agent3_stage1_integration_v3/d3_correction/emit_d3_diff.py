# -*- coding: utf-8 -*-
"""emit_d3_diff.py

Emits the exact, deterministic unified diff of the corrected RC03 V4
descendant against its authenticated parent 92D1A3EC, line by line, with
no context fuzz, plus the byte accounting.  Also writes the native
`fc /n` comparison for an independent second opinion.

Usage: python emit_d3_diff.py
"""
from __future__ import print_function

import difflib
import hashlib
import json
import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", ".."))
PARENT = os.path.join(
    REPO, "models", "pandey_kumar_mode1", "329_agent6_c00_pipeline",
    "restart_variant_rc03_v4", "f42_mixed_uel_restart_aware_rc03_v4.for")
CAND = os.path.join(HERE, "f42_mixed_uel_restart_aware_rc03_v4_d3.for")


def lines(p):
    return open(p, "rb").read().decode("latin-1").split("\n")


def main():
    a, b = lines(PARENT), lines(CAND)
    ab, bb = open(PARENT, "rb").read(), open(CAND, "rb").read()
    ud = list(difflib.unified_diff(
        a, b, fromfile="a/PARENT_92D1A3EC_f42_mixed_uel_restart_aware_rc03_v4.for",
        tofile="b/D3_f42_mixed_uel_restart_aware_rc03_v4_d3.for",
        n=2, lineterm=""))
    out = os.path.join(HERE, "D3_SOURCE_DIFF_92D1A3EC_TO_D3.diff")
    with open(out, "w", encoding="latin-1", newline="\n") as fh:
        fh.write("\n".join(ud) + "\n")

    # native second opinion
    nat = subprocess.run(["fc", "/n", PARENT, CAND], stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, timeout=120,
                         stdin=subprocess.DEVNULL)
    natp = os.path.join(HERE, "_work", "fc_native.txt")
    os.makedirs(os.path.dirname(natp), exist_ok=True)
    open(natp, "wb").write(nat.stdout)

    added = [l[1:] for l in ud if l.startswith("+") and not l.startswith("+++")]
    removed = [l[1:] for l in ud if l.startswith("-") and not l.startswith("---")]
    hunk_headers = [l for l in ud if l.startswith("@@")]
    rec = {
        "parent": os.path.relpath(PARENT, REPO).replace("\\", "/"),
        "parent_bytes": len(ab),
        "parent_sha256": hashlib.sha256(ab).hexdigest().upper(),
        "candidate": os.path.basename(CAND),
        "candidate_bytes": len(bb),
        "candidate_sha256": hashlib.sha256(bb).hexdigest().upper(),
        "byte_delta": len(bb) - len(ab),
        "diff_file": os.path.basename(out),
        "native_fc_output": os.path.relpath(natp, HERE).replace("\\", "/"),
        "native_fc_exit": nat.returncode,
        "hunks": len(hunk_headers),
        "hunk_headers": hunk_headers,
        "lines_added": len(added),
        "lines_removed": len(removed),
        "line_delta": len(b) - 1 - (len(a) - 1),
        "added_lines": added,
        "removed_lines": removed,
    }
    with open(os.path.join(HERE, "D3_DIFF_RECORD.json"), "w",
              encoding="utf-8", newline="\n") as fh:
        json.dump(rec, fh, indent=1, sort_keys=True)
    print(json.dumps({k: rec[k] for k in
                      ("parent_sha256", "candidate_sha256", "parent_bytes",
                       "candidate_bytes", "byte_delta", "hunks",
                       "lines_added", "lines_removed",
                       "native_fc_exit")}, indent=1))


if __name__ == "__main__":
    main()
