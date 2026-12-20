#!/usr/bin/env python3
"""Register one CASE2_PATHAHEAD_RERUN_V1 cycle in the three guarded-execution tables.

The per-cycle DC/SOLVE contracts must exist in:
  1. .agents/scripts/Invoke-GuardedSsh.ps1          (bounded upload destination allowlist)
  2. scripts/hpc/preflight_package49_authorization.py (G0_EXP5_PREFLIGHT_PROFILES)
  3. scripts/hpc/exp_v5_g0_patch_trust_root.py      (constants + G0_PROFILES binding)

Rather than rebuilding the entry text, this clones the previous cycle's entries and
substitutes the cycle tokens plus every hash from the newly built package manifests.
That keeps formatting/escaping byte-identical to the already-qualified entries.
Idempotent: a cycle already present is left untouched. After editing, both Python
modules are imported and checked against the manifests.

Usage:
  python register_c2_pa_cycle.py --cycle 8 --u-tag 006462
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PKG_BASE = ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
GUARD = ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"
PREFLIGHT = ROOT / "scripts/hpc/preflight_package49_authorization.py"
TRUSTROOT = ROOT / "scripts/hpc/exp_v5_g0_patch_trust_root.py"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def rd(p: Path) -> str:
    with p.open("r", encoding="utf-8", newline="") as fh:
        return fh.read()


def wr(p: Path, text: str) -> None:
    with p.open("w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def context(cycle: int, u_tag: str, variant: str = "") -> dict:
    v = variant.strip().upper()
    cc_base = f"{cycle:02d}"
    if v:
        cc = cc_base + v
        cc_l = cc_base + v.lower()
        pc = cc_base
        prev_tag = u_tag
        prev_pkg = PKG_BASE / f"P1_case2_pa_c{cc_base}_u{u_tag}_entryq"
        pkg = f"P1_case2_pa_c{cc_l}_u{u_tag}_entryq"
    else:
        cc, pc = cc_base, f"{cycle - 1:02d}"
        cc_l = cc
        pkg = f"P1_case2_pa_c{cc}_u{u_tag}_entryq"
        prev_pkg = next(iter(sorted(PKG_BASE.glob(f"P1_case2_pa_c{pc}_u*_entryq"))), None)
        if prev_pkg is None:
            raise SystemExit(f"no previous cycle package for c{pc}")
        prev_tag = re.search(r"_u(\d{6})_entryq$", prev_pkg.name).group(1)
    if not prev_pkg.is_dir():
        raise SystemExit(f"missing template package {prev_pkg}")
    d = PKG_BASE / pkg
    if not d.is_dir():
        raise SystemExit(f"missing package dir {d}")
    job, prev_job = f"PK_C2_PA_C{cc}_U{u_tag}", f"PK_C2_PA_C{pc}_U{prev_tag}"
    dc = json.loads((d / f"dc/M1_{job}_EQ_DC_MANIFEST.json").read_text(encoding="utf-8"))
    sv = json.loads((d / f"solve/M1_{job}_EQ_MANIFEST.json").read_text(encoding="utf-8"))
    if dc["canonical_mesh_sha256"] != sv["canonical_mesh_sha256"]:
        raise SystemExit("DC/SOLVE mesh identity mismatch")
    return {
        "cc": cc, "cc_l": cc_l, "pc": pc, "variant": v, "cycle": cycle, "u_tag": u_tag, "prev_tag": prev_tag,
        "job": job, "prev_job": prev_job,
        "dc_id": f"{job}_EQ_DC_EXACT_BINDING_V1", "sv_id": f"{job}_EQ_EXACT_BINDING_V1",
        "prev_dc_id": f"{prev_job}_EQ_DC_EXACT_BINDING_V1", "prev_sv_id": f"{prev_job}_EQ_EXACT_BINDING_V1",
        "dc_manifest": sha(d / f"dc/M1_{job}_EQ_DC_MANIFEST.json"),
        "sv_manifest": sha(d / f"solve/M1_{job}_EQ_MANIFEST.json"),
        "dc_pbs": sha(d / f"dc/submit_{job}_EQ_DC.pbs"),
        "sv_pbs": sha(d / f"solve/submit_{job}_EQ.pbs"),
        "dc_exec": sha(d / "dc/cb_exec_mode_v3.txt"), "dc_auth": sha(d / "dc/cb_attempt_auth_v1.txt"),
        "dc_obst": sha(d / "dc/cb_obstacle_v1.txt"),
        "sv_exec": sha(d / "solve/cb_exec_mode_v3.txt"), "sv_auth": sha(d / "solve/cb_attempt_auth_v1.txt"),
        "sv_obst": sha(d / "solve/cb_obstacle_v1.txt"),
        "mesh": dc["canonical_mesh_sha256"], "deck": dc["launched_deck_sha256"],
        "d_lb": dc["contract_summary"]["d_lb_digest"], "conn": dc["contract_summary"]["conn_digest"],
        "nphys": dc["nphys"], "nnode": dc["nnode"],
    }


def retag(text: str, c: dict) -> str:
    if c.get("variant"):
        reps = [
            (c["prev_job"], c["job"]),
            (f"pk_c2_pa_c{c['pc']}_u{c['prev_tag']}", f"pk_c2_pa_c{c['cc_l']}_u{c['u_tag']}"),
            (f"mode1_c2_pa_c{c['pc']}_u{c['prev_tag']}", f"mode1_c2_pa_c{c['cc_l']}_u{c['u_tag']}"),
            (f"CB_R2_P1_C2_PA_C{c['pc']}", f"CB_R2_P1_C2_PA_C{c['cc']}"),
            (f"isLaneBP1C2PaC{c['pc']}", f"isLaneBP1C2PaC{c['cc']}"),
            (f"LANE_B_P1_C2_PA_C{c['pc']}", f"LANE_B_P1_C2_PA_C{c['cc']}"),
        ]
        for old, new in reps:
            text = text.replace(old, new)
        return text
    for old, new in (
        (c["prev_job"], c["job"]),
        (f"c2_pa_c{c['pc']}_u{c['prev_tag']}", f"c2_pa_c{c['cc']}_u{c['u_tag']}"),
        (f"C{c['pc']}", f"C{c['cc']}"),
        (f"c{c['pc']}", f"c{c['cc']}"),
    ):
        text = text.replace(old, new)
    return text


def rehash(text: str, c: dict, stage: str) -> str:
    subs = [
        (r'("uel_anchor_sha256": ")[0-9A-F]{64}', "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111"),
        (r'("manifest_sha(?:256)?": ")[0-9A-F]{64}', c["dc_manifest"] if stage == "dc" else c["sv_manifest"]),
        (r'("pbs_sha(?:256)?": ")[0-9A-F]{64}', c["dc_pbs"] if stage == "dc" else c["sv_pbs"]),
        (r'("mesh_sha256": ")[0-9A-F]{64}', c["mesh"]),
        (r'("deck_sha256": ")[0-9A-F]{64}', c["deck"]),
        (r'("d_lb_digest": ")[0-9A-F]+', c["d_lb"]),
        (r'("conn_digest": ")[0-9A-F]+', c["conn"]),
        (r'("cb_exec_mode_sha256": ")[0-9A-F]{64}', c["dc_exec"] if stage == "dc" else c["sv_exec"]),
        (r'("cb_attempt_auth_sha256": ")[0-9A-F]{64}', c["dc_auth"] if stage == "dc" else c["sv_auth"]),
        (r'("obst_txt_sha256": ")[0-9A-F]{64}', c["dc_obst"] if stage == "dc" else c["sv_obst"]),
        (r'("dc_manifest_sha": ")[0-9A-F]{64}', c["dc_manifest"]),
        (r'("nphys": )\d+', str(c["nphys"])),
        (r'("nnode": )\d+', str(c["nnode"])),
    ]
    for pat, new in subs:
        text = re.sub(pat, lambda m, n=new: m.group(1) + n, text)
    return text


def extract_block(lines: list, start_pat: str) -> tuple:
    start = next(i for i, ln in enumerate(lines) if start_pat in ln)
    end = next(i for i in range(start + 1, len(lines)) if lines[i].strip() == "},")
    return start, end


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cycle", type=int, required=True)
    ap.add_argument("--u-tag", required=True)
    ap.add_argument("--variant", default="")
    a = ap.parse_args()
    c = context(a.cycle, a.u_tag, a.variant)

    # 1) guarded upload allowlist: clone the previous cycle's two lines
    txt = rd(GUARD)
    if f"$isLaneBP1C2PaC{c['cc']}DcUpload" in txt:
        print("guard: already registered", c["cc"])
    else:
        lines = txt.splitlines(keepends=True)
        pick = {}
        for i, ln in enumerate(lines):
            m = re.match(rf"    \$isLaneBP1C2PaC{c['pc']}(Dc|Solve)Upload ", ln)
            if m:
                pick.setdefault(m.group(1), i)
        if set(pick) != {"Dc", "Solve"}:
            raise SystemExit("guard anchor lines not found")
        block = [retag(lines[pick[k]], c) for k in ("Dc", "Solve")]
        at = max(pick.values()) + 1
        lines[at:at] = block
        txt = "".join(lines)
        glines = txt.splitlines(keepends=True)
        ci = next((i for i, ln in enumerate(glines) if "-not ($isLegacyScratch9 -or" in ln), None)
        if ci is None:
            raise SystemExit("guard chain anchor missing")
        ln = glines[ci]
        if ln.endswith("\r\n"):
            core, eol = ln[:-2], "\r\n"
        elif ln.endswith("\n"):
            core, eol = ln[:-1], "\n"
        else:
            core, eol = ln, ""
        cut = core.rfind(") -or")
        if cut < 0:
            raise SystemExit("guard chain anchor missing")
        add = f" -or $isLaneBP1C2PaC{c['cc']}DcUpload -or $isLaneBP1C2PaC{c['cc']}SolveUpload"
        glines[ci] = core[:cut] + add + core[cut:] + eol
        txt = "".join(glines)
        wr(GUARD, txt)
        print("guard: registered", c["cc"])

    # 2) preflight profiles: clone previous DC and SOLVE entries
    txt = rd(PREFLIGHT)
    had = f"'{c['dc_id']}'" in txt
    lines = [ln for ln in txt.splitlines(keepends=True)
             if f"'{c['dc_id']}'" not in ln and f"'{c['sv_id']}'" not in ln]
    out = []
    added = {"dc": False, "sv": False}
    for ln in lines:
        out.append(ln)
        if f"'{c['prev_dc_id']}'" in ln and not added["dc"]:
            out.append(rehash(retag(ln, c), c, "dc"))
            added["dc"] = True
        elif f"'{c['prev_sv_id']}'" in ln and not added["sv"]:
            out.append(rehash(retag(ln, c), c, "sv"))
            added["sv"] = True
    if not (added["dc"] and added["sv"]):
        raise SystemExit("preflight anchors not found")
    wr(PREFLIGHT, "".join(out))
    print("preflight: refreshed" if had else "preflight: registered", c["cc"])

    # 3) trust root: constants + two profile blocks
    txt = rd(TRUSTROOT)
    if f"LANE_B_P1_C2_PA_C{c['cc']}_DC_CONTRACT_ID" in txt:
        print("trustroot: already registered", c["cc"])
    else:
        lines = txt.splitlines(keepends=True)
        pick = {}
        for i, ln in enumerate(lines):
            m = re.match(rf"LANE_B_P1_C2_PA_C{c['pc']}_(DC|SOLVE)_CONTRACT_ID = ", ln)
            if m:
                pick[m.group(1)] = i
        if set(pick) != {"DC", "SOLVE"}:
            raise SystemExit("trust-root constants not found")
        at = max(pick.values()) + 1
        lines[at:at] = [retag(lines[pick[k]], c) for k in ("DC", "SOLVE")]
        s0, e0 = extract_block(lines, f"    LANE_B_P1_C2_PA_C{c['pc']}_DC_CONTRACT_ID: {{")
        dc_block = lines[s0:e0 + 1]
        s1, e1 = extract_block(lines, f"    LANE_B_P1_C2_PA_C{c['pc']}_SOLVE_CONTRACT_ID: {{")
        sv_block = lines[s1:e1 + 1]
        new_blocks = []
        for blk, stage in ((dc_block, "dc"), (sv_block, "sv")):
            blk = [rehash(retag(ln, c), c, stage) for ln in blk]
            blk[0] = re.sub(r"^    LANE_B_P1_C2_PA_C\d\d_", f"    LANE_B_P1_C2_PA_C{c['cc']}_", blk[0])
            new_blocks.extend(blk)
        lines[e1 + 1:e1 + 1] = new_blocks
        wr(TRUSTROOT, "".join(lines))
        print("trustroot: registered", c["cc"])

    # 4) import and verify
    for path, name in ((PREFLIGHT, "pf49"), (TRUSTROOT, "g0root")):
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        if name == "pf49":
            prof = mod.G0_EXP5_PREFLIGHT_PROFILES
            missing = [k for k in (c["dc_id"], c["sv_id"]) if k not in prof]
            if missing:
                raise SystemExit(f"preflight missing {missing}")
        else:
            prof = mod.G0_PROFILES
            for cid, mkey in ((c["dc_id"], "dc_manifest"), (c["sv_id"], "sv_manifest")):
                e = prof.get(cid)
                if not e or e["manifest_sha256"] != c[mkey]:
                    raise SystemExit(f"trustroot mismatch {cid}")
    print("VALIDATED_OK", c["dc_id"], c["sv_id"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
