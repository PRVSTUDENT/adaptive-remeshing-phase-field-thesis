#!/usr/bin/env python3
"""Generalized registration of a path-ahead lane package into the three guarded tables.

Clones the template entries of the Case-2 C16 cycle package and re-tags all
identifiers/hashes to the target package records (from PACKAGE_RECORDS.json).
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
from pathlib import Path

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
PKG_BASE = ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
GUARD = ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"
PREFLIGHT = ROOT / "scripts/hpc/preflight_package49_authorization.py"
TRUSTROOT = ROOT / "scripts/hpc/exp_v5_g0_patch_trust_root.py"

# template = Case-2 C16 package (already registered in all three tables)
T_JOB = "PK_C2_PA_C16_U008672"
T_CAMPAIGN = "CB_R2_P1_C2_PA_C16"
T_RUN_DC = "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c16_u008672_entryq_dc"
T_RUN_SV = "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c16_u008672_entryq_solve"
T_DECK = "PK_C2_PA_C16_U008672.inp"
T_DC_PBS = "submit_PK_C2_PA_C16_U008672_EQ_DC.pbs"
T_SV_PBS = "submit_PK_C2_PA_C16_U008672_EQ.pbs"
T_DC_MAN = "M1_PK_C2_PA_C16_U008672_EQ_DC_MANIFEST.json"
T_SV_MAN = "M1_PK_C2_PA_C16_U008672_EQ_MANIFEST.json"
T_DC_ID = "PK_C2_PA_C16_U008672_EQ_DC_EXACT_BINDING_V1"
T_SV_ID = "PK_C2_PA_C16_U008672_EQ_EXACT_BINDING_V1"
T_TRUST_DC = "LANE_B_P1_C2_PA_C16_DC_CONTRACT_ID"
T_TRUST_SV = "LANE_B_P1_C2_PA_C16_SOLVE_CONTRACT_ID"
T_SSH_DC = "$isLaneBP1C2PaC16DcUpload"
T_SSH_SV = "$isLaneBP1C2PaC16SolveUpload"
T_ATT_DC = "pk_c2_pa_c16_u008672_eq_dc_"
T_ATT_SV = "pk_c2_pa_c16_u008672_eq_"


def _sha_up(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def rd(p: Path) -> str:
    with p.open("r", encoding="utf-8", newline="") as fh:
        return fh.read()


def wr(p: Path, text: str) -> None:
    with p.open("w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def build_mapping(new: dict) -> list:
    """Ordered longest-first token replacements template -> new."""
    pairs = [
        (T_DC_ID, new["dc_id"]), (T_SV_ID, new["sv_id"]),
        (T_DC_MAN, new["dc_man"]), (T_SV_MAN, new["sv_man"]),
        (T_DC_PBS, new["dc_pbs"]), (T_SV_PBS, new["sv_pbs"]),
        (T_RUN_DC, new["run_dc"]), (T_RUN_SV, new["run_sv"]),
        (T_TRUST_DC, new["trust_dc"]), (T_TRUST_SV, new["trust_sv"]),
        (T_SSH_DC, new["ssh_dc"]), (T_SSH_SV, new["ssh_sv"]),
        (T_ATT_DC, new["att_dc"]), (T_ATT_SV, new["att_sv"]),
        (T_DECK, new["deck"]),
        (T_CAMPAIGN, new["campaign"]),
        (T_JOB, new["job_base"]),
    ]
    # lowercase job base handles lower-case path/attempt tokens not covered above
    pairs.append((T_JOB.lower(), new["job_base"].lower()))
    pairs.sort(key=lambda kv: -len(kv[0]))
    return pairs


def retag(text: str, pairs) -> str:
    for old, nw in pairs:
        if old and old != nw:
            text = text.replace(old, nw)
    return text


def rehash(text: str, recs: dict, stage: str, summary: dict) -> str:
    dc = recs["dc"]
    sv = recs["solve"]
    sub = dc if stage == "dc" else sv
    deck_up = str(sub.get("deck_sha256_upper") or summary.get("deck_sha256") or "").upper()
    subs = [
        (r'("manifest_sha(?:256)?": ")[0-9A-F]{64}', sub["manifest_sha256"]),
        (r'("pbs_sha(?:256)?": ")[0-9A-F]{64}', sub["pbs_sha256"]),
        (r'("mesh_sha256": ")[0-9A-F]{64}', sub["mesh_sha256"]),
        (r'("deck_sha256": ")[0-9A-F]{64}', deck_up),
        (r'("d_lb_digest": ")[0-9A-F]+', sub["d_lb_digest"]),
        (r'("conn_digest": ")[0-9A-F]+', sub["conn_digest"]),
        (r'("cb_exec_mode_sha256": ")[0-9A-F]{64}', sub["cb_exec_mode_sha256"]),
        (r'("cb_attempt_auth_sha256": ")[0-9A-F]{64}', sub["cb_attempt_auth_sha256"]),
        (r'("obst_txt_sha256": ")[0-9A-F]{64}', sub["obst_txt_sha256"]),
        (r'("dc_manifest_sha": ")[0-9A-F]{64}', dc["manifest_sha256"]),
        (r'("nphys": )\d+', str(int(sub["nphys"]))),
        (r'("nnode": )\d+', str(int(sub["nnode"]))),
        (r'("fn": )\d+', str(int(sub["nphys"]))),
    ]
    for pat, val in subs:
        text = re.sub(pat, lambda m, v=val: m.group(1) + v, text)
    return text


def _profile_patch(text: str, rec: dict) -> str:
    text = re.sub(r'("stage_kind": ")[^"]+(")', lambda m: m.group(1) + str(rec["stage_kind"]) + m.group(2), text)
    text = re.sub(r'("walltime_hours": )\d+', lambda m: m.group(1) + str(int(rec["walltime_hours"])), text)
    return text


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg-name", required=True)
    a = ap.parse_args()
    pkg = PKG_BASE / a.pkg_name
    recs = json.loads((pkg / "PACKAGE_RECORDS.json").read_text(encoding="utf-8"))
    summary = json.loads((pkg / "PACKAGE_BUILD_SUMMARY.json").read_text(encoding="utf-8"))
    dc, sv = recs["dc"], recs["solve"]
    new = {
        "job_base": summary["job_base"], "campaign": summary["campaign"],
        "dc_id": dc["contract_id"], "sv_id": sv["contract_id"],
        "dc_man": Path(dc["manifest_rel"]).name, "sv_man": Path(sv["manifest_rel"]).name,
        "dc_pbs": dc["pbs"], "sv_pbs": sv["pbs"],
        "run_dc": dc["run_dir"], "run_sv": sv["run_dir"],
        "deck": dc["deck_filename"],
        "trust_dc": dc["trust_const"], "trust_sv": sv["trust_const"],
        "ssh_dc": dc["ssh_guard_var"], "ssh_sv": sv["ssh_guard_var"],
        "att_dc": "/".join([dc["attempt_id"].rsplit("-", 1)[0]]) + "_",
        "att_sv": "/".join([sv["attempt_id"].rsplit("-", 1)[0]]) + "_",
    }
    # attempt prefixes end with '_' and drop the numeric suffix
    new["att_dc"] = dc["attempt_prefix"]
    new["att_sv"] = sv["attempt_prefix"]
    pairs = build_mapping(new)

    # 1) guard wrapper
    txt = rd(GUARD)
    if new["ssh_dc"].lstrip("$") + " =" in txt:
        print("guard: already registered", new["job_base"])
    else:
        lines = txt.splitlines(keepends=True)
        pick = {}
        for i, ln in enumerate(lines):
            m = re.match(r"    \$isLaneBP1C2PaC16(Dc|Solve)Upload = ", ln)
            if m:
                pick.setdefault(m.group(1), i)
        if set(pick) != {"Dc", "Solve"}:
            raise SystemExit("guard template lines not found")
        block = [retag(lines[pick["Dc"]], pairs), retag(lines[pick["Solve"]], pairs)]
        # regex needs escaped dots in filenames; template regex already escapes literal dots in tokens
        at = max(pick.values()) + 1
        lines[at:at] = block
        txt = "".join(lines)
        # chain token append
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
        add = f" -or {new['ssh_dc']} -or {new['ssh_sv']}"
        glines[ci] = core[:cut] + add + core[cut:] + eol
        txt = "".join(glines)
        wr(GUARD, txt)
        print("guard: registered", new["job_base"])

    # 2) preflight profiles
    txt = rd(PREFLIGHT)
    had = f"'{new['dc_id']}'" in txt or f"'{new['sv_id']}'" in txt
    lines = [ln for ln in txt.splitlines(keepends=True)
             if f"'{new['dc_id']}'" not in ln and f"'{new['sv_id']}'" not in ln]
    out = []
    added = {"dc": False, "sv": False}
    for ln in lines:
        out.append(ln)
        if f"'{T_DC_ID}'" in ln and not added["dc"]:
            out.append(_profile_patch(rehash(retag(ln, pairs), recs, "dc", summary), dc))
            added["dc"] = True
        elif f"'{T_SV_ID}'" in ln and not added["sv"]:
            out.append(_profile_patch(rehash(retag(ln, pairs), recs, "sv", summary), sv))
            added["sv"] = True
    if not (added["dc"] and added["sv"]):
        raise SystemExit("preflight template anchors not found")
    wr(PREFLIGHT, "".join(out))
    print("preflight: refreshed" if had else "preflight: registered", new["job_base"])

    # 3) trust root constants + blocks
    txt = rd(TRUSTROOT)
    if new["trust_dc"] in txt:
        print("trustroot: already registered", new["job_base"])
    else:
        lines = txt.splitlines(keepends=True)
        pick = {}
        for i, ln in enumerate(lines):
            if re.match(rf"{re.escape(T_TRUST_DC)} = ", ln):
                pick["DC"] = i
            elif re.match(rf"{re.escape(T_TRUST_SV)} = ", ln):
                pick["SOLVE"] = i
        if set(pick) != {"DC", "SOLVE"}:
            raise SystemExit("trust-root constants not found")
        at = max(pick.values()) + 1
        new_consts = [retag(lines[pick["DC"]], pairs), retag(lines[pick["SOLVE"]], pairs)]
        new_consts = [ln.strip("\r\n") + ("\r\n" if lines[pick["DC"]].endswith("\r\n") else "\n") for ln in new_consts]
        lines[at:at] = new_consts

        def extract_block(start_pat: str):
            s_i = next(i for i, ln in enumerate(lines) if start_pat in ln)
            e_i = next(i for i in range(s_i + 1, len(lines)) if lines[i].strip() == "},")
            return s_i, e_i

        s0, e0 = extract_block(f"    {T_TRUST_DC}: {{")
        s1, e1 = extract_block(f"    {T_TRUST_SV}: {{")
        dc_block = [retag(x, pairs) for x in lines[s0:e0 + 1]]
        sv_block = [retag(x, pairs) for x in lines[s1:e1 + 1]]
        dc_block = [rehash(x, recs, "dc", summary) for x in dc_block]
        sv_block = [rehash(x, recs, "sv", summary) for x in sv_block]
        dc_block = [_profile_patch(x, dc) for x in dc_block]
        sv_block = [_profile_patch(x, sv) for x in sv_block]
        dc_block[0] = dc_block[0].replace(T_TRUST_DC, new["trust_dc"], 1)
        sv_block[0] = sv_block[0].replace(T_TRUST_SV, new["trust_sv"], 1)
        lines[e1 + 1:e1 + 1] = dc_block + sv_block
        wr(TRUSTROOT, "".join(lines))
        print("trustroot: registered", new["job_base"])

    # 4) validate by import
    for path, name in ((PREFLIGHT, "pf49"), (TRUSTROOT, "g0root")):
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        if name == "pf49":
            prof = mod.G0_EXP5_PREFLIGHT_PROFILES
            if new["dc_id"] not in prof or new["sv_id"] not in prof:
                raise SystemExit("preflight entry missing after register")
        else:
            prof = mod.G0_PROFILES
            for cid, mkey in ((new["dc_id"], "manifest_sha256"), (new["sv_id"], "manifest_sha256")):
                e = prof.get(cid)
                if not e or e["manifest_sha256"] != (dc if cid == new["dc_id"] else sv)["manifest_sha256"]:
                    raise SystemExit(f"trustroot mismatch {cid}")
    print("VALIDATED_OK", new["dc_id"], new["sv_id"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
