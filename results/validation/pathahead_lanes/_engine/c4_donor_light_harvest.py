#!/usr/bin/env python3
"""Lightweight donor harvest for large Case-4 donor: stream DAT trajectory, select causal
prefix frame, extract ONLY that frame's DAT phys + ODB SDV/RP into a standard ev dir."""
from __future__ import annotations

import argparse, base64, gzip, json, math, re, subprocess, sys
from pathlib import Path

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
GUARDED = ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"
V2 = ROOT / "results/validation/cross_benchmark_resolution_v2"
V1 = ROOT / "results/validation/adaptive_increment_controller_v1"
ENG = ROOT / "results/validation/pathahead_lanes/_engine"
for p in (str(ROOT), str(V2), str(V1), str(ENG)):
    if p not in sys.path:
        sys.path.insert(0, p)


def ssh_exec_py(py_src: str, timeout_s: int = 900) -> str:
    hx = py_src.encode("utf-8").hex()
    cmd = f"python3 -c 'import sys;exec(bytes.fromhex(sys.argv[1]).decode())' {hx}"
    r = subprocess.run(
        ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-ExecutionPolicy", "Bypass", "-File", str(GUARDED),
         "-TimeoutSeconds", str(timeout_s), "-RemoteCommand", cmd],
        capture_output=True, text=True, timeout=timeout_s + 120,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if r.returncode != 0:
        raise RuntimeError(f"ssh failed rc={r.returncode}\nSTDOUT:{r.stdout[-2000:]}\nSTDERR:{r.stderr[-2000:]}")
    return r.stdout


def remote_bundle(pbs_id: str, job: str, adir: str, run_dir: str) -> str:
    tag = pbs_id.split(".")[0]
    dat = f"{adir}/{job}.dat"
    odb = f"{adir}/{job}.odb"
    abq = r'''import gzip, json, os
from odbAccess import openOdb
odb = openOdb(__ODB__, readOnly=True)
out = None
for sname, step in odb.steps.items():
    for fi, fr in enumerate(step.frames):
        if int(fr.incrementNumber) == __INC__:
            rec = {"step": sname, "frame_index": fi, "increment": int(fr.incrementNumber),
                   "frame_value": float(fr.frameValue), "description": str(fr.description)}
            try:
                rp = odb.rootAssembly.nodeSets["N_RP"]
            except Exception:
                rp = odb.rootAssembly.instances[list(odb.rootAssembly.instances.keys())[0]].nodeSets["N_RP"]
            try:
                rec["rp_u"] = {int(v.nodeLabel): [float(x) for x in v.data] for v in fr.fieldOutputs["U"].getSubset(region=rp).values}
                rec["rp_rf"] = {int(v.nodeLabel): [float(x) for x in v.data] for v in fr.fieldOutputs["RF"].getSubset(region=rp).values}
            except Exception:
                pass
            sdvs = {}
            for k in ("SDV1", "SDV2"):
                if k in fr.fieldOutputs:
                    fo = fr.fieldOutputs[k]
                    blks = fo.bulkDataBlocks
                    rows = []
                    if blks:
                        for blk in blks:
                            els = blk.elementLabels.tolist()
                            ips = blk.integrationPoints.tolist() if blk.integrationPoints is not None else [1] * len(els)
                            das = blk.data[:, 0].tolist() if getattr(blk.data, "ndim", 1) == 2 else blk.data.tolist()
                            rows.extend([[int(e), int(p), float(d)] for e, p, d in zip(els, ips, das)])
                    else:
                        rows = [[int(v.elementLabel), int(getattr(v, "integrationPoint", 1) or 1), float(v.data)] for v in fo.values]
                    sdvs[k] = rows
            rec["sdvs"] = sdvs
            out = {"steps": [{"step_name": sname, "frames": [rec]}]}
            break
    if out is not None:
        break
odb.close()
assert out is not None, "frame not found"
with gzip.open("/tmp/c4_frame___TAG__.json.gz", "wb", compresslevel=6) as gz:
    gz.write(json.dumps(out, separators=(",", ":")).encode("utf-8"))
'''
    remote_py = f'''import base64, gzip, json, os, re, subprocess
DAT = {json.dumps(dat)}
job = {json.dumps(job)}
pbs = {json.dumps(pbs_id)}
adir = {json.dumps(adir)}
run_dir = {json.dumps(run_dir)}
# --- Pass 1: stream DAT trajectory ---
rows = []
cur_step = cur_inc = 0
rp_u2 = rp_rf2 = None
with open(DAT, "rb") as fh:
    day = fh
    in_rp = False
    in_phys = False
    maxd = 0.0
    step_re = re.compile(rb"S T E P\\s+(\\d+)\\s+S T A T I C")
    inc_re = re.compile(rb"INCREMENT\\s+(\\d+)\\s+SUMMARY")
    rp_re = re.compile(rb"^\\s*999999\\s+([-+]?\\d+\\.\\d+E[-+]?\\d+)\\s+([-+]?\\d+\\.\\d+E[-+]?\\d+)")
    ph_re = re.compile(rb"^\\s*(\\d+)\\s+([-+]?\\d+\\.\\d+E[-+]?\\d+)\\s+([-+]?\\d+\\.\\d+E[-+]?\\d+)\\s+([-+]?\\d+\\.\\d+E[-+]?\\d+)")
    for line in fh:
        if b"INCREMENT" in line:
            m = inc_re.search(line)
            if m:
                if cur_inc > 0 and rp_u2 is not None:
                    rows.append({{"step": cur_step, "inc": cur_inc, "u2_mm": rp_u2, "rf2_kN": rp_rf2, "max_d": maxd}})
                cur_inc = int(m.group(1)); rp_u2 = rp_rf2 = None; maxd = 0.0
                continue
        if b"S T E P" in line and cur_step == 0:
            m = step_re.search(line)
            if m: cur_step = int(m.group(1))
        if b"NODE SET N_RP" in line:
            in_rp = True; in_phys = False; continue
        if b"NODE SET N_PHYS" in line:
            in_rp = False; in_phys = True; continue
        if in_rp:
            if line.lstrip().startswith(b"MAXIMUM"):
                in_rp = False; continue
            m = rp_re.match(line)
            if m:
                rp_u2 = float(m.group(1)); rp_rf2 = float(m.group(2))
            continue
        if in_phys:
            if line.lstrip().startswith(b"MAXIMUM"):
                in_phys = False
                continue
            m = ph_re.match(line)
            if m:
                dv = float(m.group(4))
                if dv > maxd: maxd = dv
            continue
    if cur_inc > 0 and rp_u2 is not None:
        rows.append({{"step": cur_step, "inc": cur_inc, "u2_mm": rp_u2, "rf2_kN": rp_rf2, "max_d": maxd}})
rows = [r for r in rows if r["step"] >= 1 and r["inc"] >= 1]
if not rows:
    raise RuntimeError("no DAT rows parsed")
peak = max(rows, key=lambda r: r["rf2_kN"])
in_band = [r for r in rows if 0.30 <= r["max_d"] <= 0.45]
if in_band:
    first_cross = min([r for r in rows if r["max_d"] >= 0.30], key=lambda r: r["inc"])
    best = min(in_band, key=lambda r: (abs(r["max_d"] - 0.30), r["inc"]))
    prefix = dict(first_cross); prefix["selection"] = "first_frame_crossing_max_d_lo"
    prefix["nearest_target_frame"] = {{"inc": best["inc"], "max_d": best["max_d"], "u2_mm": best["u2_mm"]}}
else:
    above = [r for r in rows if r["max_d"] >= 0.30]
    if above:
        prefix = dict(min(above, key=lambda r: r["inc"])); prefix["selection"] = "first_frame_above_lo_outside_hi_band"
    else:
        prefix = dict(max(rows, key=lambda r: r["max_d"])); prefix["selection"] = "max_d_below_lo_fallback"
sel_step = int(prefix["step"]); sel_inc = int(prefix["inc"])
# --- Pass 2: extract chosen frame N_RP + N_PHYS ---
phys = {{}}; rp = {{}}
marker = ("INCREMENT %6d SUMMARY" % sel_inc).encode()
with open(DAT, "rb") as fh:
    cur_step = cur_inc = 0; mode = None
    found_inc = False
    for line in fh:
        if not found_inc:
            m = inc_re.search(line) if b"INCREMENT" in line else None
            if m:
                cur_inc = int(m.group(1))
                if cur_inc == sel_inc:
                    found_inc = True
            continue
        if b"NODE SET N_RP" in line and not rp:
            mode = "rp"; continue
        if b"NODE SET N_PHYS" in line and not phys:
            mode = "phys"; continue
        if mode == "rp":
            if line.lstrip().startswith(b"MAXIMUM"):
                mode = None; continue
            m = rp_re.match(line)
            if m:
                rp["u2"] = float(m.group(1)); rp["rf2"] = float(m.group(2))
            continue
        if mode == "phys":
            if line.lstrip().startswith(b"MAXIMUM"):
                break
            m = ph_re.match(line)
            if m:
                phys[int(m.group(1))] = [float(m.group(2)), float(m.group(3)), float(m.group(4))]
            continue
if not rp or not phys:
    raise RuntimeError("failed extracting selected frame DAT blocks")
# --- ODB single frame via abaqus python ---
abq_src = r"""{abq_code}""".replace("__ODB__", repr({json.dumps(odb)}).replace("'", '"')).replace("__INC__", str(sel_inc)).replace("__TAG__", tag)
open("/tmp/abq_c4light_{tag}.py", "w").write(abq_src)
r = subprocess.run("module purge >/dev/null 2>&1; module load abaqus/2023 >/dev/null 2>&1; abaqus python /tmp/abq_c4light_{tag}.py", shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
if r.returncode != 0:
    raise RuntimeError("abaqus frame extract failed: " + r.stdout[-2000:] + " " + r.stderr[-2000:])
odb_gz = open("/tmp/c4_frame_{tag}.json.gz", "rb").read()
try:
    os.remove("/tmp/abq_c4light_{tag}.py"); os.remove("/tmp/c4_frame_{tag}.json.gz")
except Exception:
    pass
q = subprocess.run(["qstat", "-xf", "-F", "json", pbs], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
assert q.returncode == 0, q.stderr
jobj = json.loads(q.stdout)["Jobs"][pbs]; job_rec = dict(jobj); job_rec["Job_Id"] = pbs
qtxt = subprocess.check_output(["qstat", "-xf", pbs], universal_newlines=True)
out = {{
 "trajectory.json": base64.b64encode(gzip.compress(json.dumps({{"rows": rows, "peak": peak, "prefix": prefix, "sel_step": sel_step, "sel_inc": sel_inc}}, separators=(",", ":")).encode(), compresslevel=6)).decode(),
 "frame_dat.json": base64.b64encode(gzip.compress(json.dumps({{"step": sel_step, "inc": sel_inc, "rp": rp, "phys": phys}}, separators=(",", ":")).encode(), compresslevel=6)).decode(),
 "odb_extract.json.gz.b64": base64.b64encode(odb_gz).decode(),
 "qstat_xf_job.json": base64.b64encode(gzip.compress(json.dumps(job_rec, indent=2).encode(), compresslevel=6)).decode(),
 "qstat_xf.txt": base64.b64encode(gzip.compress(qtxt.encode(), compresslevel=6)).decode(),
}}
for fn in ["{{job}}.sta", "{{job}}.msg", "{{job}}_exec_record.json", "uel_energy_balance.csv", "cb_hold_receipt_v3.manifest", "cb_committed_state_v3.bin"]:
    p = os.path.join(adir, fn.format(job=job))
    if os.path.isfile(p):
        out[fn] = base64.b64encode(gzip.compress(open(p, "rb").read(), compresslevel=6)).decode()
print(json.dumps(out))
'''
    abq_code = abq.replace("\\", "\\\\") if False else abq
    return remote_py.replace("{abq_code}", abq.replace("__ODB__", "{json.dumps(odb)}").replace("__INC__", "{sel_inc}").replace("__TAG__", "{tag}"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pbs-id", required=True)
    ap.add_argument("--job", required=True)
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--inp", required=True)
    ap.add_argument("--ev-dir", required=True)
    ap.add_argument("--out-trajectory", required=True)
    ap.add_argument("--out-analysis", required=True)
    ap.add_argument("--campaign-state", default="")
    a = ap.parse_args()
    adir = f"{a.run_dir}/attempts/{a.job.lower()}_{a.pbs_id}"
    src = remote_bundle(a.pbs_id, a.job, adir, a.run_dir)
    bundle = json.loads(ssh_exec_py(src, timeout_s=900))
    ev = Path(a.ev_dir); ev = ev if ev.is_absolute() else ROOT / ev
    ev.mkdir(parents=True, exist_ok=True)
    tra = json.loads(gzip.decompress(base64.b64decode(bundle["trajectory.json"])))
    fdat = json.loads(gzip.decompress(base64.b64decode(bundle["frame_dat.json"])))
    odb_gz = base64.b64decode(bundle["odb_extract.json.gz.b64"])
    (ev / "odb_extract.json.gz").write_bytes(odb_gz)
    for fn, b64 in bundle.items():
        if fn in ("trajectory.json", "frame_dat.json", "odb_extract.json.gz.b64"):
            continue
        raw = base64.b64decode(b64)
        data = gzip.decompress(raw) if fn.endswith((".json", ".txt", ".csv", ".manifest", ".bin", ".sta", ".msg")) and fn != "qstat_xf_job.json" and fn != "qstat_xf.txt" else raw
        # all non-odb bundle entries were gzip-compressed
        data = gzip.decompress(raw)
        (ev / fn).write_bytes(data)
    # synthesize minimal A-compatible DAT for load_frame
    step, inc, rp, phys = int(fdat["step"]), int(fdat["inc"]), fdat["rp"], fdat["phys"]
    lines = ["      S T E P       %d   S T A T I C" % step,
             "  INCREMENT        %d   SUMMARY" % inc,
             "  NODE SET N_RP",
             "       999999   %.10E   %.10E" % (float(rp["u2"]), float(rp["rf2"])),
             " MAXIMUM       0.0      0.0",
             "  NODE SET N_PHYS"]
    for nid_s, vals in phys.items():
        lines.append("  %d   %.10E   %.10E   %.10E" % (int(nid_s), float(vals[0]), float(vals[1]), float(vals[2])))
    lines.append(" MAXIMUM       0.0      0.0")
    dat_name = f"{a.job}_PREFIX_S{step}_I{inc}.dat"
    (ev / dat_name).write_text("\n".join(lines) + "\n", encoding="utf-8")
    # trajectory CSV
    tp = Path(a.out_trajectory); tp = tp if tp.is_absolute() else ROOT / tp
    tp.parent.mkdir(parents=True, exist_ok=True)
    import csv
    with tp.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["step", "inc", "u2_mm", "rf2_kN", "max_d"])
        w.writeheader()
        for r in tra["rows"]:
            w.writerow(r)
    # donor analysis JSON using pa_common.load_frame + gate (requires minimal DAT + single-frame ODB)
    import pa_common as pc
    prof = pc.get_profile("case4")
    inp = Path(a.inp); inp = inp if inp.is_absolute() else ROOT / inp
    st, meta, circles = pc.load_frame(prof, ev, inp, step, inc, source_job_id=a.pbs_id, remesh_cycle=0)
    gate = pc.gate(prof, st)
    qj = json.loads((ev / "qstat_xf_job.json").read_text(encoding="utf-8"))
    sta = (ev / f"{a.job}.sta").read_text(encoding="utf-8", errors="replace") if (ev / f"{a.job}.sta").is_file() else ""
    hole_checks = []
    for c in circles:
        min_r = min(math.hypot(x - c["cx"], y - c["cy"]) for x, y in st.mesh.nodes.values())
        hole_checks.append({"cx": round(c["cx"], 6), "cy": round(c["cy"], 6), "r": round(c["r"], 6),
                            "min_node_r_mm": min_r, "untouched": bool(min_r >= c["r"] - 1.5e-5)})
    prefix = tra["prefix"]
    peak = tra["peak"]
    out = {
        "schema": "PA_DONOR_ANALYSIS", "mode": "donor", "case": "case4", "lane": "A2",
        "harvest_mode": "LIGHT_C4_PREFIX_SINGLE_FRAME",
        "job_id": a.pbs_id, "ev_dir": str(ev), "inp": str(inp), "inp_sha256": pc.sha256_upper(inp),
        "mesh": {"elems": len(st.mesh.quads) + len(st.mesh.tris), "q4": len(st.mesh.quads), "t3": len(st.mesh.tris),
                 "nodes": len(st.mesh.nodes), "hanging_ties": 0, "hole_checks": hole_checks},
        "n_frames": len(tra["rows"]), "peak_rf2_kN": float(peak["rf2_kN"]),
        "peak_frame": {"step": int(peak["step"]), "inc": int(peak["inc"]), "u2_mm": float(peak["u2_mm"])},
        "final_row": tra["rows"][-1],
        "donor_prefix": {"step": step, "inc": inc, "selection": prefix.get("selection"),
                         "u2_mm": float(prefix["u2_mm"]), "rf2_kN": float(prefix["rf2_kN"]),
                         "max_d": float(prefix["max_d"]), "max_d_exact_frame": meta["donor_max_d"],
                         "nearest_target_frame": prefix.get("nearest_target_frame")},
        "donor_prefix_meta": meta, "gate_at_donor_prefix": gate, "hole_checks": hole_checks,
        "sta_completed_successfully": "THE ANALYSIS HAS COMPLETED SUCCESSFULLY" in sta,
        "exit_status": int(qj.get("Exit_status", -1)), "job_state": qj.get("job_state"),
        "walltime": qj.get("resources_used", {}).get("walltime"), "cput": qj.get("resources_used", {}).get("cput"),
        "trajectory_csv": str(tp),
    }
    op = Path(a.out_analysis); op = op if op.is_absolute() else ROOT / op
    op.parent.mkdir(parents=True, exist_ok=True)
    op.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    if a.campaign_state:
        cp = Path(a.campaign_state); cp = cp if cp.is_absolute() else ROOT / cp
        cs = json.loads(cp.read_text(encoding="utf-8")) if cp.is_file() else {}
        cs.update({"schema": "PA_CAMPAIGN_STATE", "lane": "A2", "case": "case4",
                   "reference_peaks": {"normal_partial_kN": 0.740600, "normal_longq": "pending (disclose)", "method_a_kN": None}})
        cs["donor"] = {"job_id": a.pbs_id, "peak_rf2_kN": float(peak["rf2_kN"]), "prefix_step": step, "prefix_inc": inc,
                       "prefix_u2_mm": float(prefix["u2_mm"]), "prefix_rf2_kN": float(prefix["rf2_kN"]),
                       "prefix_max_d": float(prefix["max_d"]), "ev_dir": str(ev), "inp": str(inp), "inp_sha256": pc.sha256_upper(inp)}
        cs["peak_rf2_kN"] = max(float(cs.get("peak_rf2_kN", 0.0)), float(peak["rf2_kN"]))
        cs["peak_label"] = f"donor {a.pbs_id} (case4 D0)"
        cp.parent.mkdir(parents=True, exist_ok=True)
        cp.write_text(json.dumps(cs, indent=2) + "\n", encoding="utf-8")
    print("LIGHT_HARVEST_OK rows=", len(tra["rows"]), "prefix=", step, inc, json.dumps(out["donor_prefix"]))
    print("PEAK", peak)
    print("GATE", json.dumps({k: gate.get(k) for k in ("trigger", "boundary_trigger", "lookahead_h_trigger",
                                                       "annulus_trigger", "tip_xy", "tip_to_coarse_edge_mm",
                                                       "max_h_over_l0_lookahead_intact", "tip_to_hole_rim_mm")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
