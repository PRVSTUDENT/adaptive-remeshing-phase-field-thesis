# -*- coding: utf-8 -*-
"""
scripts/validation/build_case3_stage_n1_workstation_package311.py
=================================================================
Build self-contained portable Package 311 for university Debian 13.8 workstation imfd024:
  models/pandey_kumar_mode1/311_method_c_case3_university_workstation_portable/
and generate single portable archive:
  C:\\Users\\pruth\\Downloads\\Method_C_Case3_Stage_N1_University_PC_P311.zip

Zero Abaqus runs, zero HPC SSH/PBS, bitwise preserves commit 199a50dec & UEL DF936C9F.
"""

from __future__ import division, print_function

import hashlib
import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG311_DIR = os.path.join(
    REPO_ROOT, "models", "pandey_kumar_mode1", "311_method_c_case3_university_workstation_portable"
)
ZIP_OUT_PATH = os.path.join(
    os.path.expanduser("~"), "Downloads", "Method_C_Case3_Stage_N1_University_PC_P311.zip"
)

EXPECTED_UEL_SHA256 = "DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E"
EXPECTED_ORIG_C0_INP_SHA256 = "1B3C9A62A9644E1E9FD6E8F4AD4B2DC734D69688D80E2655B0A11F8A7A7BDDC2"

FROZEN_FILES_TO_VENDOR = (
    "models/pandey_kumar_mode1/300_method_c_case3_defect_resolution_r3/case3_defect_resolution_r3.py",
    "models/pandey_kumar_mode1/301_method_c_case3_defect_resolution_r4/case3_defect_resolution_r4.py",
    "models/pandey_kumar_mode1/301_method_c_case3_defect_resolution_r4/pdas_phase_field.py",
    "models/pandey_kumar_mode1/302_method_c_case3_uel_v2_r1/case3_uel_v2_r1.py",
    "models/pandey_kumar_mode1/303_method_c_case3_uel_v3_r1/case3_uel_v3_r1.py",
    "models/pandey_kumar_mode1/304_method_c_case3_uel_v3_r2/case3_uel_v3_r2.py",
    "models/pandey_kumar_mode1/304_method_c_case3_uel_v3_r2/f42_mixed_uel_v3_r2.for",
    "models/pandey_kumar_mode1/305_method_c_case3_stage_l_full_scale/stage_l_full_scale.py",
    "models/pandey_kumar_mode1/305_method_c_case3_stage_l_full_scale/PROSPECTIVE_ACCEPTANCE_CRITERIA.json",
    "models/pandey_kumar_mode1/306_method_c_case3_stage_m_full_scale/stage_m_launcher.py",
    "models/pandey_kumar_mode1/307_method_c_case3_stage_n_full_scale/stage_n_preflight_and_transfer.py",
    "models/pandey_kumar_mode1/307_method_c_case3_stage_n_full_scale/PROSPECTIVE_ACCEPTANCE_CRITERIA.json",
    "scripts/state_transfer/isoparametric_gp_transfer.py",
)

TEXT_LF_EXTENSIONS = (".sh", ".py", ".json", ".txt", ".md", ".inp", ".for", ".csv")


def compute_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(blk)
    return h.hexdigest().upper()


def _copy_lf(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    raw = open(src, "rb").read().replace(b"\r\n", b"\n")
    with open(dst, "wb") as fh:
        fh.write(raw)


def _normalize_tree_lf(root_dir):
    for r, _dirs, files in os.walk(root_dir):
        if "__pycache__" in r or "workstation_state" in r or r.endswith(os.sep + "results"):
            continue
        for fn in files:
            if fn.endswith(TEXT_LF_EXTENSIONS):
                fp = os.path.join(r, fn)
                raw = open(fp, "rb").read()
                norm = raw.replace(b"\r\n", b"\n")
                if norm != raw:
                    with open(fp, "wb") as wf:
                        wf.write(norm)


def _load(name, path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def build_package311(zip_out_path=ZIP_OUT_PATH):
    # 1. Verify frozen baselines before touching anything
    uel_src = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "304_method_c_case3_uel_v3_r2", "f42_mixed_uel_v3_r2.for")
    if compute_sha256(uel_src) != EXPECTED_UEL_SHA256:
        raise RuntimeError("Frozen Package 304 UEL SHA-256 mismatch!")

    orig_c0_src = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "PK_METHOD_C_CASE3_COARSE_JOB1.inp")
    if compute_sha256(orig_c0_src) != EXPECTED_ORIG_C0_INP_SHA256:
        raise RuntimeError("Legacy C0 reference .inp SHA-256 mismatch!")

    # 2. Copy UEL, criteria, conditional N2 checklist, K2 baselines, and frozen dependency chain
    _copy_lf(uel_src, os.path.join(PKG311_DIR, "uel", "f42_mixed_uel_v3_r2.for"))
    _copy_lf(
        os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "307_method_c_case3_stage_n_full_scale", "PROSPECTIVE_ACCEPTANCE_CRITERIA.json"),
        os.path.join(PKG311_DIR, "configuration", "acceptance_criteria.json"),
    )
    _copy_lf(
        os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "310_method_c_case3_stage_n1_hpc_closure", "N2_CONDITIONAL_REQUIREMENTS_CHECKLIST.json"),
        os.path.join(PKG311_DIR, "configuration", "N2_CONDITIONAL_REQUIREMENTS.json"),
    )

    ref_dir = os.path.join(PKG311_DIR, "input", "required_initial_state_files")
    _copy_lf(orig_c0_src, os.path.join(ref_dir, "PK_METHOD_C_CASE3_COARSE_JOB1.inp"))
    _copy_lf(
        os.path.join(REPO_ROOT, "results", "validation", "case3_stage_k2_c0_donor_reproduction.json"),
        os.path.join(ref_dir, "case3_stage_k2_c0_donor_reproduction.json"),
    )
    _copy_lf(
        os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_k_package304", "k2_c0_auth_u3", "PK_C3_STAGE_K2_C0_AUTH_U3_chronological_rf_u2.csv"),
        os.path.join(ref_dir, "PK_C3_STAGE_K2_C0_AUTH_U3_chronological_rf_u2.csv"),
    )

    frozen_dst_root = os.path.join(PKG311_DIR, "src", "required_frozen_dependencies")
    for rel in FROZEN_FILES_TO_VENDOR:
        _copy_lf(os.path.join(REPO_ROOT, rel.replace("/", os.sep)), os.path.join(frozen_dst_root, rel.replace("/", os.sep)))

    # 3. Generate deterministic high-precision Stage N1 .inp using frozen 306/307 generators
    sn = _load(
        "p311_build_stage_n",
        os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "307_method_c_case3_stage_n_full_scale", "stage_n_preflight_and_transfer.py"),
    )
    sl, ml = sn.sl, sn.ml
    mesh = sl.parse_case3_mesh_and_sets_from_inp(os.path.join(ref_dir, "PK_METHOD_C_CASE3_COARSE_JOB1.inp"))
    nodes, quads, tris, nsets, equations = mesh["nodes"], mesh["quads"], mesh["tris"], mesh["nsets"], mesh["equations"]
    phase_nids = sorted(set(n for c in list(quads.values()) + list(tris.values()) for n in c))
    props_mat = (0.2850, 0.002280, 210.0, 0.30, 1.0e-7)
    h_zero = {(e, g): 0.0 for e in quads for g in range(1, 5)}
    h_zero.update({(e, 1): 0.0 for e in tris})
    lb0 = {n: 0.0 for n in phase_nids}
    ub1 = {n: 1.0 for n in phase_nids}

    n1_inp_out = os.path.join(PKG311_DIR, "input", "PK_C3_STAGE_N1_C0_CONSTR.inp")
    ml.write_case3_full_scale_v3_r2_deck_hp(
        n1_inp_out, nodes, quads, tris, nsets, equations,
        props_mat, h_zero, sn.build_stage_n1_step_lines(), lb0, ub1,
        pen_c=1.0, commit_stat_tol=1.0e-6, commit_feas_tol=1.0e-7, snapshot_flag=1,
        heading="PK_C3_STAGE_N1_C0_CONSTR: FULL-GEOMETRY CONSTRAINED C0 DONOR (PKG307 16-DIGIT HP)",
    )
    deck_chk = sn.validate_serialized_stage_n_deck_strict(
        n1_inp_out, expected_n_phys=4671, expected_n_u5=4812, max_coord_err=1.0e-12
    )
    if not deck_chk["strict_deck_valid"]:
        raise RuntimeError("Generated N1 .inp failed N0-DECK-01 validation: %r" % deck_chk)

    # Verify bytewise parity (outside heading comment) against Package 310 .inp
    pkg310_inp = os.path.join(
        REPO_ROOT, "models", "pandey_kumar_mode1", "310_method_c_case3_stage_n1_hpc_closure", "PK_C3_STAGE_N1_C0_CONSTR.inp"
    )
    l_new = open(n1_inp_out, "r", encoding="utf-8").read().splitlines()
    l_310 = open(pkg310_inp, "r", encoding="utf-8").read().splitlines()
    if len(l_new) != len(l_310):
        raise RuntimeError("N1 .inp line count differs from Pkg 310 (%d != %d)" % (len(l_new), len(l_310)))
    diffs = [i + 1 for i, (a, b) in enumerate(zip(l_new, l_310)) if a != b]
    if diffs != [2]:
        raise RuntimeError("N1 .inp unexpectedly differs from Pkg 310 at lines: %r" % diffs)

    # Remove any runtime-only outputs if previously created inside source package
    for rt_dir in ("results", "workstation_state"):
        p_rt = os.path.join(PKG311_DIR, rt_dir)
        if os.path.isdir(p_rt):
            shutil.rmtree(p_rt)
    for r, dirs, _f in os.walk(PKG311_DIR):
        for d in list(dirs):
            if d == "__pycache__":
                shutil.rmtree(os.path.join(r, d))

    # Normalize LF across package tree BEFORE computing hashes
    _normalize_tree_lf(PKG311_DIR)

    # Assert exact UEL SHA-256 preserved after normalization
    uel_pkg = os.path.join(PKG311_DIR, "uel", "f42_mixed_uel_v3_r2.for")
    if compute_sha256(uel_pkg) != EXPECTED_UEL_SHA256:
        raise RuntimeError("Copied Package 311 UEL SHA-256 mismatch!")

    # Bind exact core hashes in authorization_candidate.json (preserving live_execution_authorized=False)
    cand_p = os.path.join(PKG311_DIR, "configuration", "authorization_candidate.json")
    cand = json.load(open(cand_p, "r", encoding="utf-8"))
    cand["live_execution_authorized"] = False
    cand["authorized_by_user_confirmation"] = False
    cand["n1_dc_reservation_id"] = None
    cand["n1_solve_reservation_id"] = None
    cand["required_hashes"] = {
        "package_manifest_sha256": None,
        "inp_sha256": compute_sha256(n1_inp_out),
        "uel_sha256": compute_sha256(uel_pkg),
        "execution_limits_sha256": compute_sha256(os.path.join(PKG311_DIR, "configuration", "execution_limits.json")),
        "acceptance_criteria_sha256": compute_sha256(os.path.join(PKG311_DIR, "configuration", "acceptance_criteria.json")),
    }
    with open(cand_p, "w", encoding="utf-8", newline="\n") as cf:
        json.dump(cand, cf, indent=2)
        cf.write("\n")

    # 4. Security & portability scan across Package 311 source before manifesting
    for r, _dirs, files in os.walk(PKG311_DIR):
        for fn in files:
            if not fn.endswith((".sh", ".py", ".json", ".inp", ".for", ".txt")):
                continue
            fp = os.path.join(r, fn)
            rel = os.path.relpath(fp, PKG311_DIR).replace("\\", "/")
            if rel.startswith("src/required_frozen_dependencies/"):
                continue
            raw_b = open(fp, "rb").read()
            if raw_b.startswith(b"version https://git-lfs.github.com/spec/"):
                raise RuntimeError("Git LFS pointer found in %s" % rel)
            if fn.endswith((".sh", ".inp", ".for")) and b"\r\n" in raw_b:
                raise RuntimeError("CRLF found in %s" % rel)
            if rel.endswith((".sh", ".py")) and rel not in ("tests/offline_smoke_tests/test_pkg311_workstation_offline.py",):
                txt = raw_b.decode("utf-8", errors="replace")
                for bad_tok in ("D:\\", "C:\\", "powershell.exe", "qsub ", "Teams-SolidSQUAD", "rclone.conf"):
                    if bad_tok in txt:
                        raise RuntimeError("Forbidden Windows/HPC/credential token %r in %s" % (bad_tok, rel))

    # 5. Write manifests (SOURCE_PROVENANCE.json, PACKAGE_MANIFEST.json, SHA256SUMS.txt)
    man_dir = os.path.join(PKG311_DIR, "manifests")
    os.makedirs(man_dir, exist_ok=True)
    prov_p = os.path.join(man_dir, "SOURCE_PROVENANCE.json")
    provenance = {
        "package_id": "311_method_c_case3_university_workstation_portable",
        "frozen_stage_n_commit": "199a50dec8f4a599f8f7ae08b25d459796d3cc6d",
        "package_310_review_handoff": "HND-METHODC-CASE3-PKG310-OFFLINE-20261208-001",
        "uel_path": "uel/f42_mixed_uel_v3_r2.for",
        "uel_sha256": EXPECTED_UEL_SHA256,
        "inp_path": "input/PK_C3_STAGE_N1_C0_CONSTR.inp",
        "inp_sha256": compute_sha256(n1_inp_out),
        "inp_line_count": len(l_new),
        "inp_diff_vs_pkg310_lines": diffs,
        "orig_c0_ref_sha256_in_pkg": compute_sha256(os.path.join(ref_dir, "PK_METHOD_C_CASE3_COARSE_JOB1.inp")),
    }
    with open(prov_p, "w", encoding="utf-8", newline="\n") as pf:
        json.dump(provenance, pf, indent=2)
        pf.write("\n")

    all_rel_files = []
    for r, _dirs, files in os.walk(PKG311_DIR):
        for fn in files:
            full = os.path.join(r, fn)
            rel = os.path.relpath(full, PKG311_DIR).replace("\\", "/")
            if rel in ("manifests/PACKAGE_MANIFEST.json", "manifests/SHA256SUMS.txt"):
                continue
            if rel.startswith("results/") or rel.startswith("workstation_state/") or "/__pycache__/" in rel:
                continue
            all_rel_files.append(rel)
    all_rel_files.sort()

    files_meta = {}
    sha_lines = []
    total_bytes = 0
    for rel in all_rel_files:
        fp = os.path.join(PKG311_DIR, rel.replace("/", os.sep))
        sz = os.path.getsize(fp)
        h = compute_sha256(fp)
        total_bytes += sz
        files_meta[rel] = {
            "sha256": h,
            "bytes": int(sz),
            "executable": bool(rel.endswith(".sh")),
        }
        sha_lines.append("%s  %s" % (h.lower(), rel))

    man_p = os.path.join(man_dir, "PACKAGE_MANIFEST.json")
    manifest_obj = {
        "schema": "PORTABLE_PACKAGE_MANIFEST_V1",
        "package_id": "311_method_c_case3_university_workstation_portable",
        "file_count": len(all_rel_files),
        "total_uncompressed_bytes": int(total_bytes),
        "files": files_meta,
    }
    with open(man_p, "w", encoding="utf-8", newline="\n") as mf:
        json.dump(manifest_obj, mf, indent=2)
        mf.write("\n")

    sums_p = os.path.join(man_dir, "SHA256SUMS.txt")
    with open(sums_p, "w", encoding="utf-8", newline="\n") as sf:
        for ln in sha_lines:
            sf.write(ln + "\n")

    manifest_sha = compute_sha256(man_p)

    # 6. Create portable ZIP preserving LF and POSIX executable modes (0755 for .sh)
    zip_abs = os.path.abspath(zip_out_path)
    os.makedirs(os.path.dirname(zip_abs), exist_ok=True)
    zip_rel_list = list(all_rel_files) + ["manifests/PACKAGE_MANIFEST.json", "manifests/SHA256SUMS.txt"]
    zip_rel_list.sort()

    with zipfile.ZipFile(zip_abs, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for rel in zip_rel_list:
            fp = os.path.join(PKG311_DIR, rel.replace("/", os.sep))
            data = open(fp, "rb").read()
            zi = zipfile.ZipInfo(rel, date_time=(2026, 12, 8, 12, 0, 0))
            zi.create_system = 3  # Unix
            zi.compress_type = zipfile.ZIP_DEFLATED
            mode = (stat.S_IFREG | (0o755 if rel.endswith(".sh") else 0o644))
            zi.external_attr = (mode & 0xFFFF) << 16
            zf.writestr(zi, data)

    # 7. Extract ZIP cleanly in temp dir and run self-contained verification
    with tempfile.TemporaryDirectory() as td:
        with zipfile.ZipFile(zip_abs, "r") as zf:
            zf.extractall(td)
        ep = _load("p311_verify_ep", os.path.join(td, "src", "execution_provenance.py"))
        chk = ep.verify_package_integrity(td, expected_uel_sha256=EXPECTED_UEL_SHA256)
        if not chk["verified"]:
            raise RuntimeError("Extracted ZIP failed integrity verification: %r" % chk)
        sem = ep.verify_semantic_deck_equivalence(td)
        if not sem["semantic_equivalence_pass"]:
            raise RuntimeError("Extracted ZIP failed semantic deck verification: %r" % sem)
        smk = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", os.path.join(td, "tests", "offline_smoke_tests"), "-v"],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120,
        )
        if smk.returncode != 0:
            raise RuntimeError("Extracted ZIP smoke tests failed:\n%s" % smk.stdout)

    return {
        "package_dir": PKG311_DIR,
        "zip_path": zip_abs,
        "zip_sha256": compute_sha256(zip_abs),
        "zip_bytes": int(os.path.getsize(zip_abs)),
        "uncompressed_bytes": int(total_bytes + os.path.getsize(man_p) + os.path.getsize(sums_p)),
        "file_count_in_zip": len(zip_rel_list),
        "package_manifest_sha256": manifest_sha,
        "inp_sha256": compute_sha256(n1_inp_out),
        "uel_sha256": compute_sha256(uel_pkg),
        "execution_limits_sha256": compute_sha256(os.path.join(PKG311_DIR, "configuration", "execution_limits.json")),
        "acceptance_criteria_sha256": compute_sha256(os.path.join(PKG311_DIR, "configuration", "acceptance_criteria.json")),
        "archive_files": zip_rel_list,
    }


if __name__ == "__main__":
    summary = build_package311()
    print(json.dumps({k: v for k, v in summary.items() if k != "archive_files"}, indent=2))
    print("Files packed:", summary["file_count_in_zip"])
