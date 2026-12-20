#!/usr/bin/env python3
"""Harvest a completed Case 2 conforming-cycle SOLVE (or DC) from the cluster into a local EV dir.

Reuses the guarded SSH wrapper and the verified ODB extraction pattern.
"""
from __future__ import annotations

import argparse
import base64
import gzip
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
GUARDED = ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"


def ssh_exec_py(py_src: str, timeout_s: int = 480) -> str:
    hx = py_src.encode("utf-8").hex()
    cmd = f"python3 -c 'import sys;exec(bytes.fromhex(sys.argv[1]).decode())' {hx}"
    r = subprocess.run(
        ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-ExecutionPolicy", "Bypass", "-File", str(GUARDED),
         "-TimeoutSeconds", str(timeout_s), "-RemoteCommand", cmd],
        capture_output=True, text=True, timeout=timeout_s + 60,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if r.returncode != 0:
        raise RuntimeError(f"ssh failed rc={r.returncode}\nSTDOUT:\n{r.stdout[-2000:]}\nSTDERR:\n{r.stderr[-2000:]}")
    return r.stdout


def harvest_solve(pbs_id: str, job: str, run_dir: str, ev_dir: Path, pkg_solve_dir: Path, out_json: Path | None) -> int:
    tag = pbs_id.split(".")[0]
    adir = f"{run_dir}/attempts/{job.lower()}_{pbs_id}"
    ev_dir.mkdir(parents=True, exist_ok=True)
    abq_code = f'''import gzip, json
from odbAccess import openOdb
odb = openOdb("{adir}/{job}.odb", readOnly=True)
asm = odb.rootAssembly
inst = asm.instances[list(asm.instances.keys())[0]]
n_rp = asm.nodeSets["N_RP"] if "N_RP" in asm.nodeSets else inst.nodeSets["N_RP"]
steps_out = []
for sname, step in odb.steps.items():
    frames_out = []
    for fi, fr in enumerate(step.frames):
        inc = int(fr.incrementNumber)
        rec = {{"step": sname, "frame_index": fi, "increment": inc, "frame_value": float(fr.frameValue), "description": str(fr.description)}}
        u_rp = fr.fieldOutputs["U"].getSubset(region=n_rp).values
        rf_rp = fr.fieldOutputs["RF"].getSubset(region=n_rp).values
        rec["rp_u"] = {{int(v.nodeLabel): [float(x) for x in v.data] for v in u_rp}}
        rec["rp_rf"] = {{int(v.nodeLabel): [float(x) for x in v.data] for v in rf_rp}}
        sdvs = {{}}
        for k in ("SDV1", "SDV2"):
            if k in fr.fieldOutputs:
                fo = fr.fieldOutputs[k]
                blks = fo.bulkDataBlocks
                if blks:
                    rows = []
                    for blk in blks:
                        els = blk.elementLabels.tolist()
                        ips = blk.integrationPoints.tolist() if blk.integrationPoints is not None else [1] * len(els)
                        das = blk.data[:, 0].tolist() if getattr(blk.data, "ndim", 1) == 2 else blk.data.tolist()
                        rows.extend([[int(e), int(p), float(d)] for e, p, d in zip(els, ips, das)])
                    sdvs[k] = rows
                else:
                    vals = fo.values
                    sdvs[k] = [[int(v.elementLabel), int(getattr(v, "integrationPoint", 1) or 1), float(v.data)] for v in vals]
        rec["sdvs"] = sdvs
        frames_out.append(rec)
    steps_out.append({{"step_name": sname, "frames": frames_out}})
odb.close()
with gzip.open("/tmp/ext_{tag}.json.gz", "wb", compresslevel=1) as gz:
    gz.write(json.dumps({{"steps": steps_out}}, separators=(",", ":")).encode("utf-8"))
'''
    remote_py = f'''import base64, gzip, json, os, subprocess
q = subprocess.run(["qstat", "-xf", "-F", "json", "{pbs_id}"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
assert q.returncode == 0, q.stderr
jobj = json.loads(q.stdout)["Jobs"]["{pbs_id}"]
job_rec = dict(jobj); job_rec["Job_Id"] = "{pbs_id}"
qtxt = subprocess.check_output(["qstat", "-xf", "{pbs_id}"], universal_newlines=True)
open("/tmp/abq_{tag}.py", "w").write({json.dumps(abq_code)})
r = subprocess.run("module purge >/dev/null 2>&1; module load abaqus/2023 >/dev/null 2>&1; abaqus python /tmp/abq_{tag}.py", shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
assert r.returncode == 0, r.stdout + "\\n" + r.stderr
odb_gz = open("/tmp/ext_{tag}.json.gz", "rb").read()
out = {{
    "qstat_xf_job.json": base64.b64encode(gzip.compress(json.dumps(job_rec, indent=2).encode("utf-8"), compresslevel=1)).decode("ascii"),
    "qstat_xf.txt": base64.b64encode(gzip.compress(qtxt.encode("utf-8"), compresslevel=1)).decode("ascii"),
    "odb_extract.json.gz": base64.b64encode(odb_gz).decode("ascii"),
}}
os.remove("/tmp/abq_{tag}.py"); os.remove("/tmp/ext_{tag}.json.gz")
for fn in ["cb_committed_state_v3.bin", "cb_hold_receipt_v3.manifest", "uel_energy_balance.csv", "{job}.sta", "{job}.dat", "{job}.msg", "{job}_exec_record.json", "cb_obstacle_v1.txt"]:
    p = os.path.join("{adir}", fn)
    if os.path.isfile(p):
        out[fn] = base64.b64encode(gzip.compress(open(p, "rb").read(), compresslevel=1)).decode("ascii")
sl = "{run_dir}/submit_{job}.log"
if os.path.isfile(sl):
    out["submit_{job}.log"] = base64.b64encode(gzip.compress(open(sl, "rb").read(), compresslevel=1)).decode("ascii")
print(json.dumps(out))
'''
    bundle = json.loads(ssh_exec_py(remote_py, timeout_s=480))
    for fn, b64 in bundle.items():
        raw = base64.b64decode(b64)
        (ev_dir / fn).write_bytes(raw if fn.endswith(".json.gz") else gzip.decompress(raw))
    if pkg_solve_dir is not None:
        ev_sub = pkg_solve_dir / "evidence" / pbs_id
        ev_sub.mkdir(parents=True, exist_ok=True)
        for fn in ("qstat_xf_job.json", "qstat_xf.txt", f"{job}.sta", "uel_energy_balance.csv",
                   "cb_hold_receipt_v3.manifest", f"{job}_exec_record.json", f"submit_{job}.log"):
            if (ev_dir / fn).is_file():
                (ev_sub / fn).write_bytes((ev_dir / fn).read_bytes())
    q_js = json.loads((ev_dir / "qstat_xf_job.json").read_text(encoding="utf-8"))
    sta = (ev_dir / f"{job}.sta").read_text(encoding="utf-8", errors="replace")
    completed = "THE ANALYSIS HAS COMPLETED SUCCESSFULLY" in sta
    summary = {
        "pbs_job_id": pbs_id,
        "job": job,
        "run_dir": run_dir,
        "ev_dir": str(ev_dir),
        "exit_status": int(q_js.get("Exit_status", -1)),
        "job_state": q_js.get("job_state"),
        "walltime": q_js.get("resources_used", {}).get("walltime"),
        "cput": q_js.get("resources_used", {}).get("cput"),
        "sta_completed_successfully": completed,
        "files": {p.name: {"bytes": p.stat().st_size,
                           "sha256": __import__("hashlib").sha256(p.read_bytes()).hexdigest().upper()}
                  for p in sorted(ev_dir.iterdir()) if p.is_file()},
    }
    if out_json is not None:
        out_json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("pbs_job_id", "job", "exit_status", "job_state", "walltime", "cput", "sta_completed_successfully")}))
    print("HARVESTED_FILES:", len(summary["files"]))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pbs-id", required=True)
    ap.add_argument("--job", required=True)
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--ev-dir", required=True)
    ap.add_argument("--pkg-solve-dir", default="")
    ap.add_argument("--out-json", default="")
    a = ap.parse_args()
    ev = Path(a.ev_dir)
    if not ev.is_absolute():
        ev = ROOT / ev
    pkg = (ROOT / a.pkg_solve_dir) if a.pkg_solve_dir else None
    out = (ROOT / a.out_json) if a.out_json else None
    return harvest_solve(a.pbs_id, a.job, a.run_dir, ev, pkg, out)


if __name__ == "__main__":
    raise SystemExit(main())
