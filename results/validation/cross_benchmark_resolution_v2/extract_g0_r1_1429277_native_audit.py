#!/usr/bin/env python3
"""Extract complete ODB, DAT, energy, and committed-state data for G0 R1 Stage-2 SOLVE 1429277.mmaster02."""
from __future__ import annotations

import base64
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess

REPO_ROOT = Path(__file__).resolve().parents[3]
EV_DIR = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2/native_g0_r1_1429277_solve_evidence"
GUARDED_SSH = REPO_ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"


def main() -> int:
    EV_DIR.mkdir(parents=True, exist_ok=True)
    abq_script = r'''
import json, os, sys
from odbAccess import openOdb

adir = "/scratchtemp/pr21vyci/runs/mode1_exp5r1_patch_eq_q1_solve/attempts/pk_exp5r1_patch_eq_q1_1429277.mmaster02"
odb = openOdb(os.path.join(adir, "PK_EXP5R1_PATCH_EQ_Q1.odb"), readOnly=True)
asm = odb.rootAssembly
inst = asm.instances[list(asm.instances.keys())[0]]
n_phys = asm.nodeSets["N_PHYS"] if "N_PHYS" in asm.nodeSets else inst.nodeSets["N_PHYS"]
n_rp = asm.nodeSets["N_RP"] if "N_RP" in asm.nodeSets else inst.nodeSets["N_RP"]
n_bot = asm.nodeSets["N_BOTTOM"] if "N_BOTTOM" in asm.nodeSets else inst.nodeSets["N_BOTTOM"]

steps_out = []
for sname, step in odb.steps.items():
    frames_out = []
    for fi, fr in enumerate(step.frames):
        rec = {
            "step": sname,
            "frame_index": fi,
            "increment": int(fr.incrementNumber),
            "frame_value": float(fr.frameValue),
            "description": str(fr.description),
        }
        # N_RP U and RF
        u_rp = fr.fieldOutputs["U"].getSubset(region=n_rp).values
        rf_rp = fr.fieldOutputs["RF"].getSubset(region=n_rp).values
        rec["rp_u"] = {int(v.nodeLabel): [float(x) for x in v.data] for v in u_rp}
        rec["rp_rf"] = {int(v.nodeLabel): [float(x) for x in v.data] for v in rf_rp}
        # N_BOTTOM RF
        rf_bot = fr.fieldOutputs["RF"].getSubset(region=n_bot).values
        rec["bot_rf"] = {int(v.nodeLabel): [float(x) for x in v.data] for v in rf_bot}
        # N_PHYS U (U1, U2, U3)
        u_phys = fr.fieldOutputs["U"].getSubset(region=n_phys).values
        rec["phys_u"] = {int(v.nodeLabel): [float(x) for x in v.data] for v in u_phys}
        # SDVs on umatelem (SDV1..SDV18 if present)
        sdvs = {}
        for k in sorted(fr.fieldOutputs.keys()):
            if k.startswith("SDV"):
                vals = fr.fieldOutputs[k].values
                sdvs[k] = [[int(v.elementLabel), int(v.integrationPoint), float(v.data)] for v in vals]
        rec["sdvs"] = sdvs
        frames_out.append(rec)
    steps_out.append({"step_name": sname, "frames": frames_out})

odb.close()
out_path = "/tmp/g0r1_1429277_odb_extract.json"
with open(out_path, "w") as f:
    json.dump({"steps": steps_out}, f)
print("ODB_EXTRACT_WRITTEN:", out_path, os.path.getsize(out_path))
'''

    remote_wrapper = f'''
import base64, gzip, hashlib, json, os, subprocess
adir = "/scratchtemp/pr21vyci/runs/mode1_exp5r1_patch_eq_q1_solve/attempts/pk_exp5r1_patch_eq_q1_1429277.mmaster02"
rdir = "/scratchtemp/pr21vyci/runs/mode1_exp5r1_patch_eq_q1_solve"
open("/tmp/ext_g0r1_1429277.py", "w").write({json.dumps(abq_script)})
cmd = "module purge >/dev/null 2>&1; module load abaqus/2023 >/dev/null 2>&1; abaqus python /tmp/ext_g0r1_1429277.py"
r = subprocess.run(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
assert r.returncode == 0, f"abaqus python failed: {{r.stdout}}\\n{{r.stderr}}"
odb_json = open("/tmp/g0r1_1429277_odb_extract.json", "rb").read()
os.remove("/tmp/ext_g0r1_1429277.py")
os.remove("/tmp/g0r1_1429277_odb_extract.json")

# Collect hashes of all attempt artifacts + lightweight files
all_hashes = {{}}
for fn in sorted(os.listdir(adir)):
    p = os.path.join(adir, fn)
    if os.path.isfile(p):
        all_hashes[fn] = {{"bytes": os.path.getsize(p), "sha256": hashlib.sha256(open(p, "rb").read()).hexdigest().upper()}}

keep = {{
    "odb_extract.json": odb_json,
    "PK_EXP5R1_PATCH_EQ_Q1_exec_record.json": open(os.path.join(adir, "PK_EXP5R1_PATCH_EQ_Q1_exec_record.json"), "rb").read(),
    "cb_hold_receipt_v3.manifest": open(os.path.join(adir, "cb_hold_receipt_v3.manifest"), "rb").read(),
    "uel_energy_balance.csv": open(os.path.join(adir, "uel_energy_balance.csv"), "rb").read(),
    "PK_EXP5R1_PATCH_EQ_Q1.sta": open(os.path.join(adir, "PK_EXP5R1_PATCH_EQ_Q1.sta"), "rb").read(),
    "PK_EXP5R1_PATCH_EQ_Q1.dat": open(os.path.join(adir, "PK_EXP5R1_PATCH_EQ_Q1.dat"), "rb").read(),
    "PK_EXP5R1_PATCH_EQ_Q1.msg": open(os.path.join(adir, "PK_EXP5R1_PATCH_EQ_Q1.msg"), "rb").read(),
    "PK_EXP5R1_PATCH_EQ_Q1_stdout.log": open(os.path.join(adir, "PK_EXP5R1_PATCH_EQ_Q1_stdout.log"), "rb").read(),
    "submit_PK_EXP5R1_PATCH_EQ_Q1.log": open(os.path.join(rdir, "submit_PK_EXP5R1_PATCH_EQ_Q1.log"), "rb").read(),
    "cb_committed_state_v3.bin": open(os.path.join(adir, "cb_committed_state_v3.bin"), "rb").read(),
}}
q = subprocess.run(["qstat", "-xf", "1429277.mmaster02"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
keep["qstat_xf_1429277.txt"] = q.stdout

bundle = {{
    "all_attempt_hashes": all_hashes,
    "files_gz_b64": {{k: base64.b64encode(gzip.compress(v)).decode("ascii") for k, v in keep.items()}},
}}
print("BEGIN_SOLVE_BUNDLE")
print(json.dumps(bundle))
print("END_SOLVE_BUNDLE")
'''
    b64 = base64.b64encode(remote_wrapper.encode("utf-8")).decode("ascii")
    r = subprocess.run(
        [
            "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-File", str(GUARDED_SSH),
            "-RemoteCommand", f"python3 -c 'import base64; exec(base64.b64decode(\\\"{b64}\\\"))'",
        ],
        capture_output=True, text=True, check=True,
    )
    txt = r.stdout + "\n" + r.stderr
    m = re.search(r"BEGIN_SOLVE_BUNDLE\r?\n(.*?)\r?\nEND_SOLVE_BUNDLE", txt, re.S)
    assert m, txt[:1000]
    bundle = json.loads(m.group(1))
    (EV_DIR / "attempt_artifact_hashes.json").write_text(json.dumps(bundle["all_attempt_hashes"], indent=2) + "\n", encoding="utf-8")
    for k, v in bundle["files_gz_b64"].items():
        raw = gzip.decompress(base64.b64decode(v))
        (EV_DIR / k).write_bytes(raw)
        print(f"SAVED {k}: {len(raw)} B SHA256={hashlib.sha256(raw).hexdigest().upper()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
