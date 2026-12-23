import json, csv, re, hashlib
from pathlib import Path
from PIL import Image
R = Path(r"D:\Master thesis\autonomous-driver-v1")
EV = R / "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence"
BASELINES = {"C1": (0.793233, 0.788708), "C2": (0.544716, 0.597955), "C3": (5.134822, 4.7237), "C4": (0.740600, 0.725083)}
CASES = [
    ("C1", "1431138", "case1_real_v21disc4l0", "PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0", "case1_v16.json", "P0_case1_disc4l0_donor_v21/PK_C1_DISC4L0_D0.inp"),
    ("C2", "1431139", "case2_real_v21disc4l0", "PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0", "case2_v10.json", "P1_case2_disc4l0_donor_v21/PK_C2_DISC4L0_D0.inp"),
    ("C3", "1431140", "case3_real_v21disc4l0", "PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_MQ64", "case3_v9.json", "P3_case3_disc4l0_donor_v21/PK_C3_DISC4L0_D0.inp"),
    ("C4", "1431141", "case4_real_v21disc4l0_annuli", "PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0", "case4_v16.json", "P2_case4_disc4l0_donor_v21/PK_C4_DISC4L0_D0.inp"),
]

def sha(p):
    h = hashlib.sha256(); h.update(Path(p).read_bytes()); return h.hexdigest().upper()

def make_composite(case_dir: Path, wanted_cycles):
    figdir = case_dir / "figures/cycle_mesh_damage"
    pngs = []
    for p in sorted(figdir.glob("*.png")):
        m = re.search(r"cycle_(\d+)_", p.name)
        if not m: continue
        pngs.append((int(m.group(1)), p))
    by_c = {}
    for c, p in pngs: by_c.setdefault(c, p)
    chosen = [by_c[c] for c in wanted_cycles if c in by_c]
    if len(chosen) < 4:
        # fallback evenly distributed
        allp = [p for c, p in pngs if p not in chosen]
        chosen = (chosen + allp)[:4]
    if not chosen: return None
    ims = [Image.open(p).convert("RGB") for p in chosen]
    maxw = max(im.width for im in ims); maxh = max(im.height for im in ims)
    comp = Image.new("RGB", (2*maxw, 2*maxh), "white")
    for i, im in enumerate(ims):
        comp.paste(im, ((i%2)*maxw, (i//2)*maxh))
    out = figdir / f"{case_dir.name}_composite_selected_cycles.png"
    comp.save(out)
    return str(out.relative_to(R)).replace("\\", "/")

report = {"schema": "DISC4L0_V21_HARVEST_20261222_V1", "baselines": {"Normal": {"C1":0.793233,"C2":0.544716,"C3":5.134822,"C4":0.740600}, "MethodA": {"C1":0.788708,"C2":0.597955,"C3":4.7237,"C4":0.725083}}, "scope_tolerances": "hold gate +/-5% RF2 with documented opt-in snap exception; healing==0; severance RF2<=5% peak; max 3 halvings; peak within 5% of Normal= PASS and report Method A comparison", "cases": {}}
for cid, jid, dname, job, cfg, donor in CASES:
    p = EV / dname
    rs = json.loads((p/"run_summary.json").read_text()) if (p/"run_summary.json").exists() else {}
    qa = json.loads((p/"harvest_audit.json").read_text()) if (p/"harvest_audit.json").exists() else {}
    fh = json.loads((p/"full_history.json").read_text()).get("rows", []) if (p/"full_history.json").exists() else []
    cyc = [x for x in fh if x.get("kind") == "CYCLE_ATTEMPT"]
    acc = [x for x in cyc if x.get("accepted") is True]
    rej = [x for x in cyc if x.get("accepted") is not True]
    cr = list(csv.DictReader((p/"cycle_cost_breakdown.csv").open())) if (p/"cycle_cost_breakdown.csv").exists() else []
    norm, ma = BASELINES[cid]
    peak = rs.get("peak_rf2_kN")
    entry = {
        "job_id": jid, "job_name": job, "config": cfg, "donor_deck": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/" + donor,
        "evidence_dir": str(p.relative_to(R)).replace("\\", "/"),
        "status": rs.get("status"), "termination_reason": rs.get("termination_reason"),
        "accepted_cycles": len(acc), "rejected_cycles": len(rej), "rejected_attempts_count": rs.get("rejected_attempts_count"),
        "peak_rf2_kN": peak, "peak_vs_normal_pct": round((peak/norm-1)*100, 3) if peak else None,
        "peak_vs_methodA_pct": round((peak/ma-1)*100, 3) if peak else None,
        "peak_5pct_normal_pass": bool(peak and abs(peak/norm-1) <= 0.05),
        "peak_5pct_methodA_pass": bool(peak and abs(peak/ma-1) <= 0.05),
        "final_rf2_kN": rs.get("final_rf2_kN"), "final_rf2_pct_of_peak": rs.get("final_rf2_pct_of_peak"),
        "severance_achieved": bool(rs.get("severance_achieved")),
        "d_healing_accepted": sum(float(x.get("d_healing_count") or 0) for x in acc),
        "h_healing_accepted": sum(float(x.get("h_healing_count") or 0) for x in acc),
        "snap_exceptions": [{k: x.get(k) for k in ("cycle", "attempt_id", "rf2_end_kN", "rf2_pct_of_peak", "rf2_hold_end_jump_pct", "e_fr_hold_end_jump_pct", "snap_exception_applied", "snap_exception_reasons")} for x in cyc if x.get("snap_exception_applied")],
        "rejected_cycles_detail": [{k: x.get(k) for k in ("cycle", "attempt_id", "status", "rf2_end_kN", "rf2_pct_of_peak", "rf2_hold_end_jump_pct", "rejection_reason", "rejection_reasons", "elems")} for x in rej],
        "elements_start_accepted": int(float(acc[0].get("elems") or 0)) if acc else None,
        "elements_max_accepted": max((int(float(x.get("elems") or 0)) for x in acc), default=None),
        "elements_max_all_attempts": max((int(float(x.get("elems") or 0)) for x in cyc), default=None),
        "cost_rows": len(cr), "cost_total_cycle_sec": round(sum(float(x.get("total_cycle_sec") or 0) for x in cr), 3),
        "cost_solver_sec": round(sum(float(x.get("abaqus_solve_sec") or 0) for x in cr), 3),
        "cost_includes_rejected_cycles": True,
        "per_cycle_figures": len(list((p/"figures/cycle_mesh_damage").glob("*.png"))) if (p/"figures/cycle_mesh_damage").exists() else 0,
        "snapshots": len(list(p.rglob("mesh_damage_snapshot.json"))),
        "qstat": qa.get("qstat"),
        "evidence_hashes": {fn: sha(p/fn) for fn in ["run_summary.json","full_history.csv","full_history.json","cycle_cost_breakdown.csv","harvest_audit.json",f"qstat_xf_{jid}.mmaster02.txt"] if (p/fn).exists()},
    }
    if cid == "C1": entry["composite"] = make_composite(p, [1, 8, 15, 21])
    elif cid == "C3": entry["composite"] = make_composite(p, [1, 2, 3, 4, 5])
    elif cid == "C4": entry["composite"] = make_composite(p, [1, 3, 5, 6])
    else:
        entry["composite"] = None
        entry["failure_diagnosis"] = {
            "donor_attempt_rejected": 1,
            "failure_phase": (fh[0].get("failure_phase") if fh else None),
            "failure_reason": (fh[0].get("failure_reason") if fh else None),
            "rejection_reason": (fh[0].get("rejection_reason") if fh else None),
            "donor_elems": (fh[0].get("elems") if fh else None),
            "total_increments": (fh[0].get("total_increments") if fh else None),
            "total_cutbacks": (fh[0].get("total_cutbacks") if fh else None),
            "total_iterations": (fh[0].get("total_iterations") if fh else None),
            "solver_wall_sec": (fh[0].get("solver_wall_sec") if fh else None),
            "abaqus_msg_errors": ["***ERROR: TOO MANY ATTEMPTS MADE FOR THIS INCREMENT", "***ERROR: THE ANALYSIS HAS BEEN TERMINATED DUE TO PREVIOUS ERRORS. ALL OUTPUT REQUESTS HAVE BEEN WRITTEN FOR THE LAST CONVERGED INCREMENT."],
            "abaqus_dat_warning": "40 elements are distorted ... element set WarnElemDistorted (coarse donor deck)",
            "observed_final_state": "Step-1 inc104 time=0.206; 10 cutbacks; 325 iterations; slow convergence, line-search scale ~1e-2 at damage DOF3 (node 2916), largest damage increment at notch tip node 3193",
            "one_fix": "Framework constrained Laplacian quality repair of C2 donor mesh (fixed boundaries/slit/hole; positive Jacobians; h<=l0/2 preserved): bad triangles <10deg 40->0; bad <15deg 91->5; 123 nodes moved, max move 0.012973 mm; disc max sqrt-area h/l0=0.454047, max-edge=0.483385; annulus max=0.44573; 1/1 hole untouched",
            "r1_job": "1431205", "r1_job_name": "PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R1", "r1_config": "case2_v11.json",
            "r1_donor_sha256": "68798F0343B904B926F00D8D669A5B7367B1C1620DD8F956E9C3CDAC27F3F4EF",
        }
    report["cases"][cid] = entry
    print(cid, json.dumps({k: entry[k] for k in ["status","accepted_cycles","rejected_cycles","peak_rf2_kN","peak_vs_normal_pct","peak_vs_methodA_pct","peak_5pct_normal_pass","peak_5pct_methodA_pass","final_rf2_pct_of_peak","severance_achieved","d_healing_accepted","h_healing_accepted","elements_start_accepted","elements_max_accepted","cost_total_cycle_sec","cost_solver_sec","per_cycle_figures","snapshots","composite"]}), "snaps", len(entry["snap_exceptions"]), "rej", entry["rejected_cycles_detail"])

out = R / "results/validation/adaptive_increment_controller_v1/DISC4L0_V21_HARVEST_20261223.json"
out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
md = ["# Disc4l0 V21 harvest — 23 Dec 2026", "",
      "| Case | PBS | Status | Acc/Rej cycles | Peak kN | vs Normal | vs Method A | 5% Normal/MethodA | Terminal % peak severed | Healing d/h | Snaps | Elements start->max (incl rej max) | Cost incl rejected (solver s) | Figures/ snapshots |",
      "|---|---|---|---:|---:|---:|---:|:---:|---:|---:|---:|---|---:|---:|"]
for cid in ["C1","C2","C3","C4"]:
    e=report["cases"][cid]
    md.append(f"| {cid} | {e['job_id']} | {e['status']} | {e['accepted_cycles']}/{e['rejected_cycles']} | {e['peak_rf2_kN']} | {e['peak_vs_normal_pct']}% | {e['peak_vs_methodA_pct']}% | {'PASS' if e['peak_5pct_normal_pass'] else 'FAIL'}/{'PASS' if e['peak_5pct_methodA_pass'] else 'FAIL'} | {e['final_rf2_pct_of_peak']}% {'YES' if e['severance_achieved'] else 'NO'} | {e['d_healing_accepted']:.0f}/{e['h_healing_accepted']:.0f} | {len(e['snap_exceptions'])} | {e['elements_start_accepted']}->{e['elements_max_accepted']} ({e['elements_max_all_attempts']}) | {e['cost_total_cycle_sec']:.3f} ({e['cost_solver_sec']:.3f}) | {e['per_cycle_figures']}/{e['snapshots']} |")
md += ["", "C1 snap exception: cycle21 RF2_HOLD_JUMP -6.2115% outside ±5%, accepted only under documented snap exception (hold-end 0.514% peak <40%, E_FR jump +1.9103% <=10%, falling RF, healing 0, disclosed). C1 peak -5.062% vs Normal FAILS strict Normal 5% criterion by 0.062 pp; -4.517% vs Method A PASSES 5%. Honest note; no wider refinement without owner approval.",
       "C2 1431139 FAILED_COARSE_DONOR (donor rejected, 0 cycles); 40 distorted sliver triangles near notch-tip damage zone; Step-1 failed at inc104 after 10 cutbacks. One fix: constrained Laplacian quality repair of C2 donor (40->0 bad <10deg; 91->5 bad <15; h limits preserved; hole untouched; no wider region); R1 submitted as 1431205 running.",
       "C3 peak -21.065% Normal / -14.195% Method A FAILS both; stopped c5 rejected RF2_HOLD_JUMP -7.1345% at 68.9043% peak (snap exception not eligible); accepted c4 terminal 80.6622% peak; not severed.",
       "C4 peak -2.111% Normal / -0.016% Method A PASSES both; stopped c6 rejected RF2_HOLD_JUMP -7.301% at 69.4815% peak (snap exception not eligible); accepted c5 terminal 90.2578% peak; not severed."]
(R/"results/validation/adaptive_increment_controller_v1/DISC4L0_V21_HARVEST_20261223.md").write_text("\n".join(md)+"\n",encoding="utf-8")
print("WROTE", out, "and MD")
