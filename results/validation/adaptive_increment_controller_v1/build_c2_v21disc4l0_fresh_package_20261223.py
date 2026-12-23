#!/usr/bin/env python3
"""Build fresh C2 coarse-donor backup with early multi-hotspot refinement (new run dir)."""
import copy, hashlib, json, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent; REPO=HERE.parents[2]; sys.path.insert(0,str(HERE))
import build_autodrv_stageb_packages as stageb
CFG_DIR=HERE/"autonomous_driver_configs"
def sha256_file(p):
    h=hashlib.sha256()
    with p.open("rb") as fh:
        for c in iter(lambda: fh.read(1<<20), b""): h.update(c)
    return h.hexdigest()
SPEC={
 "case_id":"case2","config_name":"case2_v22.json",
 "out_dir":"P1_case2_singlejob_v21disc4l0_fresh_entryq",
 "bundle_name":"AUTODRV_C2_BUNDLE.tar.gz",
 "pbs_name":"submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_FRESH.pbs",
 "manifest_name":"M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_FRESH_MANIFEST.json",
 "job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_FRESH",
 "run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_fresh_entryq",
 "contract_id":"AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_FRESH",
 "batch_name":"M1_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_FRESH",
 "campaign_id":"AUTODRV_V1_CASE2_V21DISC4L0_FRESH",
 "operation_id":"AUTODRV_V1_CASE2_SINGLEJOB_RUN_V21DISC4L0_FRESH",
 "purpose":("C2 fresh coarse-donor backup run from cycle0 (new empty run_dir) with multi-hotspot refinement enabled from start (d>=0.30 separated hotspots, 4*l0 disc R=0.03mm, 0.5*l0 guard halo, gradual rings, per-hotspot path-ahead guard, h<=l0/2), enhanced 20deg sliver repair, saturated_tol0.05, line_search=false; mediumq 64GB/36h; backup to C2 R13 cycle15 fix."),
 "walltime":"36:00:00","walltime_hours":36,"memory_gb":64,
}
def prepare_config():
    cfg=copy.deepcopy(json.loads((CFG_DIR/"case2_v21.json").read_text(encoding="utf-8")))
    cfg["title"]="C2 V21DISC4L0 FRESH coarse-donor backup + early multi-hotspot refinement"
    rb=cfg["cycle"].setdefault("rollback",{})
    rb["resume_from_accepted_cycle"]=None
    rb["restart_last_accepted_on_resume"]=False
    cfg["cycle"]["max_cycles"]=40
    old=(cfg.get("upgrade_note") or "").strip()
    cfg["upgrade_note"]=(old+" | " if old else "")+("V21DISC4L0_FRESH backup: fresh coarse-donor run from cycle0 in new run_dir with multi-hotspot enabled from start (hole-right early guard), enhanced 20deg sliver repair, saturated_tol0.05, line_search=false; same donor/R=4*l0/gates/peak/healing/hold/snap; mediumq 64GB/36h.")
    cfg["v22_change_note"]="23 Dec 2026: fresh coarse-donor start cycle0 with early multi-hotspot enabled; backup run for C2 R13 c15 fix; no checkpoint/resume."
    out=CFG_DIR/SPEC["config_name"]; out.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n"); return out
def main():
    cp=prepare_config(); csha=sha256_file(cp); built=stageb.build_one(SPEC)
    donor="models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_disc4l0_donor_v21/PK_C2_DISC4L0_D0.inp"
    built.update({"config_name":SPEC["config_name"],"config_sha256":csha.upper(),"donor_deck":donor,"donor_sha256":sha256_file(REPO/donor).upper(),
                  "packaged_manifest_path":"models/pandey_kumar_mode1/336_autonomous_driver_v1/"+SPEC["out_dir"]+"/"+SPEC["manifest_name"]})
    out=HERE/"C2_V21DISC4L0_FRESH_PACKAGE_BUILD_20261223.json"; out.write_text(json.dumps(built,indent=2,sort_keys=True)+"\n",encoding="utf-8"); print(json.dumps(built,indent=2,sort_keys=True))
if __name__=="__main__": main()
