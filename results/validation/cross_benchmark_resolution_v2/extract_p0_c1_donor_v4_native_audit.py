#!/usr/bin/env python3
"""Harvest terminal attempt artifacts + Abaqus ODB extraction for P0 Case 1 V4 Solve (1429337.mmaster02)."""
from __future__ import annotations

import base64
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parents[3]
EV_DIR = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2/native_p0_c1_donor_v4_solve_evidence"
GUARDED_SSH = REPO_ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"

DEFAULT_JOB_ID = "1429337.mmaster02"
DEFAULT_RUN_DIR = "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v4_solve"


def main(job_id: str = DEFAULT_JOB_ID, run_dir: str = DEFAULT_RUN_DIR) -> int:
    EV_DIR.mkdir(parents=True, exist_ok=True)
    attempt_dir = f"{run_dir}/attempts/pk_c1_c00_exp5r1_donor_v4_{job_id}"
    abq_script = f'''
import json, os
from odbAccess import openOdb

adir = {json.dumps(attempt_dir)}
odb = openOdb(os.path.join(adir, "PK_C1_C00_EXP5R1_DONOR_V4.odb"), readOnly=True)
asm = odb.rootAssembly
inst = asm.instances[list(asm.instances.keys())[0]]
n_rp = asm.nodeSets["N_RP"] if "N_RP" in asm.nodeSets else inst.nodeSets["N_RP"]
n_phys = asm.nodeSets["N_PHYS"] if "N_PHYS" in asm.nodeSets else inst.nodeSets["N_PHYS"]
n_bot = asm.nodeSets["N_BOTTOM"] if "N_BOTTOM" in asm.nodeSets else inst.nodeSets["N_BOTTOM"]

steps_out = []
for sname, step in odb.steps.items():
    nframes = len(step.frames)
    frames_out = []
    for fi, fr in enumerate(step.frames):
        inc = int(fr.incrementNumber)
        is_terminal = (fi == nframes - 1)
        rec = {{
            "step": sname,
            "frame_index": fi,
            "increment": inc,
            "frame_value": float(fr.frameValue),
            "description": str(fr.description),
        }}
        u_rp = fr.fieldOutputs["U"].getSubset(region=n_rp).values
        rf_rp = fr.fieldOutputs["RF"].getSubset(region=n_rp).values
        rec["rp_u"] = {{int(v.nodeLabel): [float(x) for x in v.data] for v in u_rp}}
        rec["rp_rf"] = {{int(v.nodeLabel): [float(x) for x in v.data] for v in rf_rp}}
        if is_terminal or inc == 0:
            rf_bot = fr.fieldOutputs["RF"].getSubset(region=n_bot).values
            u_phys = fr.fieldOutputs["U"].getSubset(region=n_phys).values
            rec["bot_rf"] = {{int(v.nodeLabel): [float(x) for x in v.data] for v in rf_bot}}
            rec["phys_u"] = {{int(v.nodeLabel): [float(x) for x in v.data] for v in u_phys}}
        sdvs = {{}}
        for k in ("SDV1", "SDV2"):
            if k in fr.fieldOutputs:
                vals = fr.fieldOutputs[k].values
                sdvs[k] = [[int(v.elementLabel), int(v.integrationPoint), float(v.data)] for v in vals]
        rec["sdvs"] = sdvs
        frames_out.append(rec)
    steps_out.append({{"step_name": sname, "frames": frames_out}})

odb.close()
out_path = "/tmp/p0_c1_1429337_odb_extract.json"
with open(out_path, "w") as f:
    json.dump({{"steps": steps_out}}, f)
print("ODB_EXTRACT_WRITTEN:", out_path, os.path.getsize(out_path))
'''

    remote_wrapper = f'''
import base64, gzip, hashlib, json, os, subprocess
adir = {json.dumps(attempt_dir)}
rdir = {json.dumps(run_dir)}
open("/tmp/ext_p0_1429337.py", "w").write({json.dumps(abq_script)})
cmd = "module purge >/dev/null 2>&1; module load abaqus/2023 >/dev/null 2>&1; abaqus python /tmp/ext_p0_1429337.py"
r = subprocess.run(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
assert r.returncode == 0, f"abaqus python failed: {{r.stdout}}\\n{{r.stderr}}"
odb_raw = open("/tmp/p0_c1_1429337_odb_extract.json", "rb").read()
odb_gz = gzip.compress(odb_raw)
os.remove("/tmp/ext_p0_1429337.py")
os.remove("/tmp/p0_c1_1429337_odb_extract.json")

all_hashes = {{}}
for fn in sorted(os.listdir(adir)):
    p = os.path.join(adir, fn)
    if os.path.isfile(p):
        all_hashes[fn] = {{"bytes": os.path.getsize(p), "sha256": hashlib.sha256(open(p, "rb").read()).hexdigest().upper()}}

keep_raw = {{}}
for fn in [
    "PK_C1_C00_EXP5R1_DONOR_V4_exec_record.json",
    "cb_hold_receipt_v3.manifest",
    "uel_energy_balance.csv",
    "PK_C1_C00_EXP5R1_DONOR_V4.sta",
    "PK_C1_C00_EXP5R1_DONOR_V4.dat",
    "PK_C1_C00_EXP5R1_DONOR_V4.msg",
    "PK_C1_C00_EXP5R1_DONOR_V4_stdout.log",
    "cb_committed_state_v3.bin",
]:
    fp = os.path.join(adir, fn)
    if os.path.isfile(fp):
        keep_raw[fn] = open(fp, "rb").read()
sub_log = os.path.join(rdir, "submit_PK_C1_C00_EXP5R1_DONOR_V4.log")
if os.path.isfile(sub_log):
    keep_raw["submit_PK_C1_C00_EXP5R1_DONOR_V4.log"] = open(sub_log, "rb").read()

q = subprocess.run(["qstat", "-xf", {json.dumps(job_id)}], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
keep_raw["qstat_xf_{job_id.split('.')[0]}.txt"] = q.stdout

files_b64_gz = {{k: base64.b64encode(gzip.compress(v)).decode("ascii") for k, v in keep_raw.items()}}
files_b64_gz["odb_extract.json.gz"] = base64.b64encode(gzip.compress(odb_gz)).decode("ascii")
bundle = {{
    "all_attempt_hashes": all_hashes,
    "odb_extract_json_sha256": hashlib.sha256(odb_raw).hexdigest().upper(),
    "odb_extract_json_bytes": len(odb_raw),
    "files_gz_b64": files_b64_gz,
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
            "-RemoteCommand", f"python3 -c 'import base64; exec(base64.b64decode(\"{b64}\"))'",
        ],
        capture_output=True, text=True, check=True,
    )
    txt = r.stdout + "\n" + r.stderr
    m = re.search(r"BEGIN_SOLVE_BUNDLE\r?\n(.*?)\r?\nEND_SOLVE_BUNDLE", txt, re.S)
    assert m, txt[:1000]
    bundle = json.loads(m.group(1))
    (EV_DIR / "attempt_artifact_hashes.json").write_text(
        json.dumps({
            "all_attempt_hashes": bundle["all_attempt_hashes"],
            "odb_extract_json_sha256": bundle["odb_extract_json_sha256"],
            "odb_extract_json_bytes": bundle["odb_extract_json_bytes"],
        }, indent=2) + "\n",
        encoding="utf-8",
    )
    for k, v in bundle["files_gz_b64"].items():
        raw = gzip.decompress(base64.b64decode(v))
        (EV_DIR / k).write_bytes(raw)
        print(f"SAVED {k}: {len(raw)} B SHA256={hashlib.sha256(raw).hexdigest().upper()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:]))
