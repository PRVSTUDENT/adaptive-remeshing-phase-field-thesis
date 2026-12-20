#!/usr/bin/env python3
"""Refresh hashes/profile fields for already-registered contracts from PACKAGE_RECORDS.json."""
import argparse, json, re, sys
from pathlib import Path
ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
PKG_BASE = ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
TR = ROOT / "scripts/hpc/exp_v5_g0_patch_trust_root.py"
PF = ROOT / "scripts/hpc/preflight_package49_authorization.py"


def rehash(text: str, rec: dict, dc: dict, summary: dict, is_dc_val: bool) -> str:
    deck_up = str(rec.get("deck_sha256_upper") or summary.get("deck_sha256") or "").upper()
    subs = [
        (r'("manifest_sha(?:256)?": ")[0-9A-F]{64}', rec["manifest_sha256"]),
        (r'("pbs_sha(?:256)?": ")[0-9A-F]{64}', rec["pbs_sha256"]),
        (r'("mesh_sha256": ")[0-9A-F]{64}', rec["mesh_sha256"]),
        (r'("deck_sha256": ")[0-9A-F]{64}', deck_up),
        (r'("d_lb_digest": ")[0-9A-F]+', rec["d_lb_digest"]),
        (r'("conn_digest": ")[0-9A-F]+', rec["conn_digest"]),
        (r'("cb_exec_mode_sha256": ")[0-9A-F]{64}', rec["cb_exec_mode_sha256"]),
        (r'("cb_attempt_auth_sha256": ")[0-9A-F]{64}', rec["cb_attempt_auth_sha256"]),
        (r'("obst_txt_sha256": ")[0-9A-F]{64}', rec["obst_txt_sha256"]),
        (r'("dc_manifest_sha": ")[0-9A-F]{64}', dc["manifest_sha256"]),
        (r'("nphys": )\d+', str(int(rec["nphys"]))),
        (r'("nnode": )\d+', str(int(rec["nnode"]))),
        (r'("stage_kind": ")[^"]+(")', rec["stage_kind"]),
        (r'("walltime_hours": )\d+', str(int(rec["walltime_hours"]))),
    ]
    for pat, val in subs:
        text = re.sub(pat, lambda m, v=val: m.group(1) + v + (m.group(2) if m.lastindex and m.lastindex >= 2 else ""), text)
    return text


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg-name", required=True)
    a = ap.parse_args()
    pkg = PKG_BASE / a.pkg_name
    recs = json.loads((pkg / "PACKAGE_RECORDS.json").read_text())
    summary = json.loads((pkg / "PACKAGE_BUILD_SUMMARY.json").read_text())
    dc, sv = recs["dc"], recs["solve"]
    tr_txt = TR.read_text(encoding="utf-8")
    pf_txt = PF.read_text(encoding="utf-8")
    for kind, rec, is_dc in (("dc", dc, True), ("solve", sv, False)):
        trust = rec["trust_const"]
        start = tr_txt.find(f"    {trust}: {{")
        if start < 0:
            raise SystemExit(f"trust block missing {trust}")
        end = tr_txt.find("\n},", start)
        block = tr_txt[start:end]
        block = rehash(block, rec, dc, summary, is_dc)
        tr_txt = tr_txt[:start] + block + tr_txt[end:]
        cid = rec["contract_id"]
        lines = pf_txt.splitlines(keepends=True)
        for i, ln in enumerate(lines):
            if f"'{cid}'" in ln:
                lines[i] = rehash(ln, rec, dc, summary, is_dc)
        pf_txt = "".join(lines)
    TR.write_text(tr_txt, encoding="utf-8")
    PF.write_text(pf_txt, encoding="utf-8")
    print("REFRESHED", a.pkg_name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
