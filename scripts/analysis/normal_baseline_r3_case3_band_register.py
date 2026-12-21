#!/usr/bin/env python3
"""Register CASE3_BAND DC/SOLVE profiles and allowlists (fail-closed, no writes on assert)."""
import copy
import hashlib
import importlib.util
import json
import pprint
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PKG = ROOT / "models/pandey_kumar_mode1/normal_baseline_20261217/benchmark_longq/case3_band"
TRUST = ROOT / "scripts/hpc/exp_v5_g0_patch_trust_root.py"
PF = ROOT / "scripts/hpc/preflight_package49_authorization.py"
GATE = ROOT / "scripts/hpc/mode1_execution_gate.py"
GUARD = ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"
SUBMIT = ROOT / "scripts/hpc/Submit-Mode1Batch.ps1"
TMPL = "NORMAL_BASELINE_R3_CASE3_LONGQ_{}_V1"
NEW = "NORMAL_BASELINE_R3_CASE3_BAND_{}_V1"


def load(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest().upper()


def main():
    trust, pf = load("tband", TRUST), load("pband", PF)
    new_ids = [NEW.format(k) for k in ("DC", "SOLVE")]

    profiles, profiles_pf, records = {}, {}, {}
    for kind in ("dc", "solve"):
        folder = PKG / kind
        path = next(folder.glob("*_MANIFEST.json"))
        m = json.loads(path.read_text(encoding="utf-8"))
        j, cid = m["jobs"][0], m["g0_qualification_contract"]
        for name, digest in m["files"].items():
            assert sha(folder / name) == digest.upper(), name
        heading = None
        with (folder / j["input"]).open(encoding="utf-8") as hdr:
            for line in hdr:
                if line.strip().upper() == "*HEADING":
                    heading = next(hdr).strip()
                    break
        assert heading, "missing deck heading"
        t = copy.deepcopy(trust.G0_PROFILES[TMPL.format(kind.upper())])
        c = m["contract_summary"]
        t.update(contract_id=cid, manifest_sha256=sha(path), technical_stage=m["technical_stage"],
                 campaign_id=m["campaign_id"], stage=m["stage"], stage_kind=m["stage_kind"],
                 job=j["id"], operation=m["operation_id"], attempt_id=m["attempt_id"],
                 auth_id=m["auth_id"], reservation_id=m["reservation_id"], run_dir=m["remote_run_dir"],
                 pbs=j["pbs"], pbs_sha256=sha(folder / j["pbs"]), command=j["command"],
                 cb_exec_mode_sha256=sha(folder / "cb_exec_mode_v3.txt"),
                 cb_attempt_auth_sha256=sha(folder / "cb_attempt_auth_v1.txt"),
                 uel_filename=j["user_subroutine"], uel_sha256=m["uel_sha256"],
                 uel_anchor_sha256=m["uel_content_anchor_sha256"], deck_filename=j["input"],
                 deck_sha256=m["launched_deck_sha256"], deck_heading=heading,
                 mesh_sha256=m["canonical_mesh_sha256"], nphys=m["nphys"], nnode=m["nnode"],
                 d_lb_digest=c["d_lb_digest"], conn_digest=c["conn_digest"],
                 obst_txt_sha256=sha(folder / "cb_obstacle_v1.txt"),
                 walltime_hours=j["walltime_hours"], queue="entryq")
        if kind == "dc":
            t["attempt_prefix"] = j["id"].lower() + "_"
        else:
            t["predecessor_job"] = records["dc"]["job"]
            t["predecessor_contract_id"] = records["dc"]["cid"]
        q = copy.deepcopy(pf.G0_EXP5_PREFLIGHT_PROFILES[TMPL.format(kind.upper())])
        q.update(stage=m["stage"], job_kind=j["job_kind"], job=j["id"], run_dir=m["remote_run_dir"],
                 uel_file=j["user_subroutine"], uel_sha=m["uel_sha256"], manifest_sha=sha(path),
                 pbs_sha=sha(folder / j["pbs"]), queue="entryq", walltime_hours=j["walltime_hours"])
        if kind == "solve":
            d = records["dc"]
            q.update(dc_contract_id=d["cid"], dc_reservation_id=d["reservation"], dc_job=d["job"],
                     dc_run_dir=d["run_dir"], dc_manifest_sha=d["manifest_sha"],
                     dc_attempt_prefix=d["job"].lower() + "_", deck_heading=heading)
        profiles[cid], profiles_pf[cid] = t, q
        records[kind] = {"cid": cid, "job": j["id"], "reservation": m["reservation_id"],
                         "run_dir": m["remote_run_dir"], "manifest_sha": sha(path),
                         "pbs": j["pbs"], "manifest": path.name, "deck": j["input"]}

    ttext = TRUST.read_text(encoding="utf-8")
    marker = "\ndef _req(cond: bool, msg: str) -> None:"
    block_hdr = "# CASE3_BAND (152,876-quad RIKS) profiles."
    new_block = "\n" + block_hdr + "\nG0_PROFILES.update(" + pprint.pformat(profiles, width=110, sort_dicts=True) + ")\n"
    if block_hdr in ttext:
        ttext = re.sub(r"\n# CASE3_BAND \(152,876-quad RIKS\) profiles\.\nG0_PROFILES\.update\(.*?\)\n(?=\ndef _req)",
                       new_block, ttext, count=1, flags=re.S)
    else:
        assert ttext.count(marker) == 1
        ttext = ttext.replace(marker, new_block + marker, 1)
    solve_line = '            "NORMAL_BASELINE_R3_CASE3_LONGQ_SOLVE_V1",\n'
    assert ttext.count(solve_line) == 1
    ttext = ttext.replace(solve_line, solve_line + '            "NORMAL_BASELINE_R3_CASE3_BAND_SOLVE_V1",\n', 1)

    ptext = PF.read_text(encoding="utf-8")
    pm = "\ndef rc03v4_stage1_preflight_binding("
    pblock = "\n# CASE3_BAND preflight pins.\nG0_EXP5_PREFLIGHT_PROFILES.update(" + pprint.pformat(profiles_pf, width=110, sort_dicts=True) + ")\n"
    if "# CASE3_BAND preflight pins." in ptext:
        ptext = re.sub(r"\n# CASE3_BAND preflight pins\.\nG0_EXP5_PREFLIGHT_PROFILES\.update\(.*?\)\n(?=\ndef rc03v4_stage1_preflight_binding)",
                       pblock, ptext, count=1, flags=re.S)
    else:
        assert ptext.count(pm) == 1
        ptext = ptext.replace(pm, pblock + pm, 1)

    def add_ids(text):
        if "CASE3_BAND_DC_V1" in text:
            return text
        pair = re.compile(r"(?m)^(\s*)'NORMAL_BASELINE_R3_CASE3_LONGQ_DC_V1', "
                          r"'NORMAL_BASELINE_R3_CASE3_LONGQ_SOLVE_V1',\s*$")
        new_pair = ("\n" + r"\1'NORMAL_BASELINE_R3_CASE3_BAND_DC_V1', "
                    "'NORMAL_BASELINE_R3_CASE3_BAND_SOLVE_V1',")
        out, n = pair.subn(lambda m: m.group(0).rstrip() + m.expand(new_pair), text)
        if n:
            return out
        single = re.compile(r"(?m)^(\s*)'NORMAL_BASELINE_R3_CASE3_LONGQ_(DC|SOLVE)_V1',\s*$")
        return single.sub(lambda m: m.group(0).rstrip() + "\n" + m.group(1)
                          + "'NORMAL_BASELINE_R3_CASE3_BAND_" + m.group(2) + "_V1',", text)

    ptext = add_ids(ptext)
    gtext_gate = add_ids(GATE.read_text(encoding="utf-8"))

    gtext = GUARD.read_text(encoding="utf-8")
    if "$isCase3BandDcUpload" not in gtext:
        defs = []
        for kind in ("dc", "solve"):
            r = records[kind]
            var = "$isCase3Band" + kind.capitalize() + "Upload"
            names = ["preflight_package49_authorization.py", r["deck"],
                     "f42_mixed_uel_committed_obstacle_exp_v5_r3.for", "job_notifications.sh",
                     "n2_execution_guard.py", r["pbs"], r["manifest"], "cb_exec_mode_v3.txt",
                     "cb_exec_mode_v3.sha256", "cb_attempt_auth_v1.txt", "cb_attempt_auth_v1.sha256",
                     "cb_obstacle_v1.txt", "cb_obstacle_v1.sha256"]
            if kind == "solve":
                names.append("g0_stage1_terminal_receipt.json")
            pattern = re.escape(r["run_dir"]) + "/(?:" + "|".join(re.escape(n) for n in names) + ")$"
            defs.append("    %s = ($RemotePath -match '^%s')\n" % (var, pattern))
        anchor = "    $isNormalR3DcUpload ="
        assert gtext.count(anchor) == 1
        gtext = gtext.replace(anchor, "".join(defs) + anchor, 1)
        gmarker = " -or $isNormalR3DcUpload -or $isNormalR3SolveUpload"
        assert gtext.count(gmarker) == 1
        gtext = gtext.replace(gmarker, gmarker + " -or $isCase3BandDcUpload -or $isCase3BandSolveUpload", 1)

    stext = SUBMIT.read_text(encoding="utf-8")
    if "CASE3_BAND_DC_V1" not in stext:
        sanchor = ",'NORMAL_BASELINE_R3_CASE2R2_LONGQ_SOLVE_V1'))"
        assert stext.count(sanchor) == 1
        stext = stext.replace(sanchor, sanchor[:-2] + ",'NORMAL_BASELINE_R3_CASE3_BAND_DC_V1',"
                              "'NORMAL_BASELINE_R3_CASE3_BAND_SOLVE_V1'))", 1)

    for text, path in ((ttext, TRUST), (ptext, PF), (gtext_gate, GATE)):
        compile(text, str(path), "exec")
    for path, text in ((TRUST, ttext), (PF, ptext), (GATE, gtext_gate), (GUARD, gtext), (SUBMIT, stext)):
        path.write_bytes(text.replace("\r\n", "\n").encode("utf-8"))
    print(json.dumps(records, indent=2))


if __name__ == "__main__":
    main()
