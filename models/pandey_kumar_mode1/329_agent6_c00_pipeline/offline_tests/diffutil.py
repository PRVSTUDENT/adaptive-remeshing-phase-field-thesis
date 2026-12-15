# -*- coding: utf-8 -*-
"""diffutil.py -- line-level diff audit used by the V4 offline matrix.

Deterministic: difflib.SequenceMatcher with autojunk=False.
"""
from __future__ import print_function

import difflib

ALLOWED_FROZEN_EDIT_LINES = set(range(88, 157)) | {249}


def diff_audit(a_text, b_text, allowed=None):
    a = a_text.replace("\r\n", "\n").split("\n")
    b = b_text.replace("\r\n", "\n").split("\n")
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    removed, added = [], []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("delete", "replace"):
            for k in range(i1, i2):
                removed.append([k + 1, a[k]])
        if tag in ("insert", "replace"):
            for k in range(j1, j2):
                added.append([k + 1, b[k]])
    if allowed is None:
        allowed = ALLOWED_FROZEN_EDIT_LINES
    outside = [[n, t] for n, t in removed if n not in allowed]
    return {
        "a_lines": len(a) - 1,
        "b_lines": len(b) - 1,
        "removed_count": len(removed),
        "added_count": len(added),
        "removed": removed,
        "removed_outside_allowed_regions": len(outside),
        "removed_outside_detail": outside,
        "allowed_frozen_edit_regions": "frozen lines 88-156 (UEXTERNALDB LOP "
                                       "dispatch) and line 249 (KSTEP==1 SVARS "
                                       "load gate)",
    }
