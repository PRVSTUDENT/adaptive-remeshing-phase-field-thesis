#!/usr/bin/env python3
"""Build C2 R15: resume accepted cycle21 with final-stage band trigger tip>=0.75W (guard unchanged)."""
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
 "case_id":"case2","config_name":"case2_v24.json",
 "out_dir":"P1_case2_singlejob_v21disc4l0_r15_entryq",
 "bundle_name":"AUTODRV_C2_BUNDLE.tar.gz",
 "pbs_name":"submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R15.pbs",
 "manifest_name":"M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R15_MANIFEST.json",
 "job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R15",
 "run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_fresh_entryq",
 "contract_id":"AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R15",
 "batch_name":"M1_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R15",
 "campaign_id":"AUTODRV_V1_CASE2_V21DISC4L0_R15",
 "operation_id":"AUTODRV_V1_CASE2_SINGLEJOB_RUN_V21DISC4L0_R15",
 "purpose":("C2 V21DISC4L0_R15 owner-directed: resume accepted cycle21 from fresh run; lower final-stage band trigger from tip_x>=0.85W to tip_x>=0.75W with guard unchanged (c21 tip x .7803>=.75 triggers at cycle22; c22 tip .8875 triggers at cycle23); rectangular band x=0.75W..right edge with same y extent as selected tip/rightmost hotspot bbox, enforce h<=l0/2 inside band (base limit .5l0, no gradual ring relaxation), hotspot path guard applies outside band; same donor/R=4*l0/multi-hotspot/enhanced20deg repair/saturated_tol0.05/line_search=false/gates; mediumq 64GB/36h; run_dir fresh_entryq."),
 "walltime":"36:00:00","walltime_hours":36,"memory_gb":64,
}
def prepare_config():
    cfg=copy.deepcopy(json.loads((CFG_DIR/"case2_v23.json").read_text(encoding="utf-8")))
    cfg["title"]="C2 V21DISC4L0_R15 resume cycle21 + final-stage band trigger tip>=0.75W to right edge h<=l0/2"
    cfg["cycle"].setdefault("refinement",{})["final_stage_band"]={
        "enabled":True,
        "tip_x_fraction_of_width":0.75,
        "x_start_mode":"threshold",
        "h_limit_over_l0":0.5,
        "notes":"When current tip_x>=0.75*plate_width, add final-stage rectangular band from 0.75*W to right edge with same y extent as selected tip/rightmost hotspot bbox; enforce h<=l0/2 inside band; guard unchanged (hotspot path-ahead guard outside band, slit/hole exclusions, h guard); triggered by authentic tip position; no future path seeded before trigger."
    }
    rb=cfg["cycle"].setdefault("rollback",{})
    rb["resume_from_accepted_cycle"]=21
    old=(cfg.get("upgrade_note") or "").strip()
    cfg["upgrade_note"]=(old+" | " if old else "")+("V21DISC4L0_R15 owner-directed: resume accepted cycle21 + final-stage band trigger lowered to tip_x>=0.75W (rect x .75W..right edge, same tip/rightmost hotspot y extent, h<=l0/2 inside); guard unchanged; same multi-hotspot/hole-right guard/enhanced 20deg repair/saturated_tol0.05/line_search=false/donor/R=4*l0/gates.")
    cfg["v24_change_note"]="24 Dec 2026: R15 resume accepted c21 + final-stage band trigger tip>=0.75W; guard unchanged."
    out=CFG_DIR/SPEC["config_name"]; out.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n"); return out
def main():
    cp=prepare_config(); csha=sha256_file(cp); built=stageb.build_one(SPEC)
    donor="models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_disc4l0_donor_v21/PK_C2_DISC4L0_D0.inp"
    built.update({"config_name":SPEC["config_name"],"config_sha256":csha.upper(),"donor_deck":donor,"donor_sha256":sha256_file(REPO/donor).upper(),
                  "packaged_manifest_path":"models/pandey_kumar_mode1/336_autonomous_driver_v1/"+SPEC["out_dir"]+"/"+SPEC["manifest_name"]})
    out=HERE/"C2_V21DISC4L0_R15_PACKAGE_BUILD_20261224.json"; out.write_text(json.dumps(built,indent=2,sort_keys=True)+"\n",encoding="utf-8"); print(json.dumps(built,indent=2,sort_keys=True))
if __name__=="__main__": main()
