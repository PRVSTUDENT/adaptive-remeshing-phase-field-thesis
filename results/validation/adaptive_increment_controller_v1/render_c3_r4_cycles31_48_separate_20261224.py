#!/usr/bin/env python3
"""Render separate mesh-only/damage-only C3 R4 frames for accepted cycles31-48, then update all-cycle manifest 1-48."""
import json, hashlib, time
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.colors import Normalize
from matplotlib.patches import Circle

ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
HERE = ROOT / "results/validation/adaptive_increment_controller_v1"
EV_R4 = HERE / "autonomous_driver_v1_evidence/case3_real_v21disc4l0_r4"
HIST_R4 = EV_R4 / "full_history.json"
OLD_MANIFEST = HERE / "C3_V21DISC4L0_R3_all_cycles_separate_frames_20261223.json"
OUTDIR = HERE / "separate_frames_20261223/C3_all_cycles"
MANIFEST = HERE / "C3_V21DISC4L0_R4_all_cycles_separate_frames_20261224.json"
BOUNDS = (0.0, 65.0, 0.0, 120.0)
HOLES = [(36.5, 51.0, 10.0), (20.0, 20.0, 5.0), (20.0, 100.0, 5.0)]

def sha(p):
    h=hashlib.sha256()
    with open(p,"rb") as fh:
        for c in iter(lambda: fh.read(1<<20), b""): h.update(c)
    return h.hexdigest()

def render_cycle(cyc, row, snap_path, nodes, polys, dvals, tip):
    label=f"C3 R4 cycle {cyc:02d} ({row['attempt_id']}, {row.get('status','')})"
    fig, ax = plt.subplots(figsize=(5.4, 9.2), dpi=130)
    ax.add_collection(PolyCollection(polys, facecolors="white", edgecolors="#1f1f1f", linewidths=0.12, antialiased=True))
    for hx,hy,hr in HOLES: ax.add_patch(Circle((hx,hy),hr,facecolor="white",edgecolor="none",zorder=4))
    ax.set_xlim(BOUNDS[0],BOUNDS[1]); ax.set_ylim(BOUNDS[2],BOUNDS[3]); ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    ax.set_title(f"{label} — mesh-only ({len(polys)} elems)", fontsize=8.2)
    fig.tight_layout(); mp=OUTDIR/f"C3_cycle{cyc:02d}_mesh_only.png"; fig.savefig(mp,bbox_inches="tight",facecolor="white"); plt.close(fig)
    fig, ax = plt.subplots(figsize=(5.4, 9.2), dpi=130)
    pc=PolyCollection(polys, array=np.asarray(dvals,dtype=float), cmap="viridis", norm=Normalize(0.0,1.0),
                      edgecolors="none", linewidths=0.0, antialiased=False)
    ax.add_collection(pc)
    for hx,hy,hr in HOLES: ax.add_patch(Circle((hx,hy),hr,facecolor="white",edgecolor="none",zorder=4))
    if tip[0] is not None: ax.plot(float(tip[0]),float(tip[1]),marker="*",color="#ff2d2d",markersize=10,zorder=6)
    ax.set_xlim(BOUNDS[0],BOUNDS[1]); ax.set_ylim(BOUNDS[2],BOUNDS[3]); ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    ax.set_title(f"{label} — damage-only (no mesh edges)", fontsize=8.2)
    cb=fig.colorbar(pc,ax=ax,fraction=0.046,pad=0.03,label="damage d"); cb.ax.tick_params(labelsize=6)
    fig.tight_layout(); dp=OUTDIR/f"C3_cycle{cyc:02d}_damage_only.png"; fig.savefig(dp,bbox_inches="tight",facecolor="white"); plt.close(fig)
    return mp, dp

def main():
    OUTDIR.mkdir(parents=True, exist_ok=True)
    rows=json.loads(HIST_R4.read_text())["rows"]
    acc=[r for r in rows if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted") is True]
    acc.sort(key=lambda r:int(r["cycle"]))
    old=json.loads(OLD_MANIFEST.read_text())
    old_frames={int(f["cycle"]):f for f in old["frames"]}
    records=[]; t0=time.time()
    for r in acc:
        cyc=int(r["cycle"]); att=str(r["attempt_id"])
        if cyc <= 30:
            if cyc not in old_frames:
                raise SystemExit(f"MISSING old frame cycle {cyc}")
            rec=dict(old_frames[cyc])
            # keep original R2 snapshot provenance for cycles 1-30
            records.append(rec)
            continue
        sp=EV_R4/"attempts"/att/"mesh_damage_snapshot.json"
        if not sp.exists():
            raise SystemExit(f"MISSING snapshot {sp}")
        s=json.loads(sp.read_text())
        if int(s.get("cycle", -1)) != cyc:
            raise SystemExit(f"cycle mismatch {cyc} {sp} {s.get('cycle')}")
        nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}
        dn={int(x[0]):float(x[1]) for x in s["d_node"]}
        polys=[]; dvals=[]
        for q in s["quads"]:
            ids=[int(x) for x in q[1:]]; polys.append([nodes[i] for i in ids]); dvals.append(sum(dn.get(i,0.0) for i in ids)/len(ids))
        for tr in s["tris"]:
            ids=[int(x) for x in tr[1:]]; polys.append([nodes[i] for i in ids]); dvals.append(sum(dn.get(i,0.0) for i in ids)/len(ids))
        tip=s.get("tip_xy_mm") or [None,None]
        mp,dp=render_cycle(cyc,r,sp,nodes,polys,dvals,tip)
        records.append({
            "cycle":cyc,"attempt_id":att,"status":r.get("status"),"accepted":True,
            "rf2_end_kN":r.get("rf2_end_kN"),"rf2_pct_of_peak":r.get("rf2_pct_of_peak"),
            "rf2_hold_end_jump_pct":r.get("rf2_hold_end_jump_pct"),"elems":r.get("elems"),
            "u2_end_mm":r.get("u2_end_mm"),"d_max":round(float(max(dvals)),4),
            "snapshot_path":str(sp.relative_to(ROOT)).replace("\\","/"),"snapshot_sha256":sha(sp),
            "mesh_only_path":str(mp.relative_to(ROOT)).replace("\\","/"),"mesh_only_sha256":sha(mp),
            "damage_only_path":str(dp.relative_to(ROOT)).replace("\\","/"),"damage_only_sha256":sha(dp),
            "mesh_only_bytes":mp.stat().st_size,"damage_only_bytes":dp.stat().st_size,
        })
        print(f"rendered C3 R4 cycle {cyc}/{acc[-1]['cycle']} {att} elems={r.get('elems')} dmax={max(dvals):.3f}", flush=True)
    records.sort(key=lambda f:int(f["cycle"]))
    manifest={
        "schema":"C3_V21DISC4L0_R4_ALL_CYCLES_SEPARATE_FRAMES_V1",
        "case_id":"case3","job_id":"1431324.mmaster02","status":"RUNNING",
        "job_name":"PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R4_MQ64",
        "latest_accepted_cycle":int(records[-1]["cycle"]),
        "cycles":[int(r["cycle"]) for r in records],"cycles_count":len(records),
        "frames_count":len(records),"files_count":len(records)*2,
        "bounds_mm":list(BOUNDS),"holes_mm":HOLES,
        "first_cycles_1_30_provenance":"C3 R3/R2 separate frames retained; snapshots in case3_real_v21disc4l0_r2",
        "cycles_31_latest_provenance":"fresh R4 snapshots downloaded from remote run_dir attempts",
        "script":str(Path(__file__).resolve().relative_to(ROOT)).replace("\\","/"),
        "script_sha256":sha(Path(__file__).resolve()),
        "prior_manifest":str(OLD_MANIFEST.relative_to(ROOT)).replace("\\","/"),
        "prior_manifest_sha256":sha(OLD_MANIFEST),
        "elapsed_sec":round(time.time()-t0,2),
        "frames":records,
    }
    MANIFEST.write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps({"manifest":str(MANIFEST),"cycles":len(records),"files":len(records)*2,"elapsed_sec":manifest["elapsed_sec"]}))

if __name__=="__main__":
    main()
