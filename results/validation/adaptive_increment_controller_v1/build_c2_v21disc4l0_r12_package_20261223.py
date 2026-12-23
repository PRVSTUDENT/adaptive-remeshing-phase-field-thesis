#!/usr/bin/env python3
"""Build C2 V21DISC4L0 R12: cycle8 resume, near-saturated pin tol 0.05 (R11 divergence at d .9687)."""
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
 "case_id":"case2","config_name":"case2_v20.json",
 "out_dir":"P1_case2_singlejob_v21disc4l0_r12_entryq",
 "bundle_name":"AUTODRV_C2_BUNDLE.tar.gz",
 "pbs_name":"submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R12.pbs",
 "manifest_name":"M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R12_MANIFEST.json",
 "job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R12",
 "run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_r1_entryq",
 "contract_id":"AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R12",
 "batch_name":"M1_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R12",
 "campaign_id":"AUTODRV_V1_CASE2_V21DISC4L0_R12",
 "operation_id":"AUTODRV_V1_CASE2_SINGLEJOB_RUN_V21DISC4L0_R12",
 "purpose":("C2 V21DISC4L0_R12 cycle8 resume multi-hotspot hole-right refinement guard: R11 1431323 stopped at accepted c8, c9 h1_r8 diverged at phase DOF node5873 d=0.9687 and node3760 d=0.9587 unpinned at tol=0.02; R12 sets damage_pin.saturated_tol=0.05 (pins d>=0.95), same c8 donor/4*l0 disc+hole-right guard/gradual rings/halo0.5*l0/repair/line_search=false; mediumq 64GB/36h."),
 "walltime":"36:00:00","walltime_hours":36,"memory_gb":64,
}
def prepare_config():
    cfg=copy.deepcopy(json.loads((CFG_DIR/"case2_v19.json").read_text(encoding="utf-8")))
    cfg["title"]="C2 V21DISC4L0_R12 checkpoint-resume cycle8 + multi-hotspot hole-right guard + saturated_tol0.05"
    cfg["cycle"].setdefault("damage_pin",{})["saturated_tol"]=0.05
    rb=cfg["cycle"].setdefault("rollback",{}); rb["resume_from_accepted_cycle"]=8
    old=(cfg.get("upgrade_note") or "").strip()
    cfg["upgrade_note"]=(old+" | " if old else "")+("V21DISC4L0_R12: R11 c9 divergence at phase DOF node5873(d=.9687),3760(d=.9587) unpinned at tol.02; raise damage_pin.saturated_tol to .05 (pins d>=.95); same c8 resume/multi-hotspot hole-right disc+guard/gradual rings/halo.5l0/enhanced repair/line_search=false/gates.")
    cfg["v20_change_note"]="23 Dec 2026: R12 saturated_tol 0.05 after R11 c9 near-saturated node divergence; same cycle8 donor/multi-hotspot/gates."
    out=CFG_DIR/SPEC["config_name"]; out.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n"); return out
def main():
    cp=prepare_config(); csha=sha256_file(cp); built=stageb.build_one(SPEC)
    donor="models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_disc4l0_donor_v21/PK_C2_DISC4L0_D0.inp"
    built.update({"config_name":SPEC["config_name"],"config_sha256":csha.upper(),"donor_deck":donor,"donor_sha256":sha256_file(REPO/donor).upper(),
                  "packaged_manifest_path":"models/pandey_kumar_mode1/336_autonomous_driver_v1/"+SPEC["out_dir"]+"/"+SPEC["manifest_name"]})
    out=HERE/"C2_V21DISC4L0_R12_PACKAGE_BUILD_20261223.json"; out.write_text(json.dumps(built,indent=2,sort_keys=True)+"\n",encoding="utf-8"); print(json.dumps(built,indent=2,sort_keys=True))
if __name__=="__main__": main()
