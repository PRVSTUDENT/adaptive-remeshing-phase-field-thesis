# -*- coding: utf-8 -*-
"""Package 308 offline smoke verification (0 Abaqus runs, 0 HPC SSH, 0 PBS)."""
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("pkg308_gate", os.path.join(HERE, "stage_n_hpc_audit_and_transfer.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

manifest = json.load(open(os.path.join(HERE, "PACKAGE_MANIFEST.json"), "r", encoding="utf-8"))
for fname, exp_sha in manifest["files"].items():
    fpath = os.path.join(HERE, fname)
    assert os.path.isfile(fpath), "Missing package file: %s" % fname
    act = mod.compute_sha256(fpath)
    assert act == exp_sha, "SHA-256 mismatch for %s (%s != %s)" % (fname, act, exp_sha)

print("PKG308_HPC_STAGE_N_SMOKE_IMPORT_PASS (%d files verified)" % len(manifest["files"]))
