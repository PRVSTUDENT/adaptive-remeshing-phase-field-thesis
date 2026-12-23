#!/usr/bin/env python3
"""Build C3 V21DISC4L0 R4: Muse-directed checkpoint-resume cycle30, max_cycles80, mediumq."""
import copy, hashlib, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb
CFG_DIR = HERE / "autonomous_driver_configs"

def sha256_file(p):
    h=hashlib.sha256()
    with p.open("rb") as fh:
        for c in iter(lambda: fh.read(1<<20), b""): h.update(c)
    return h.hexdigest()

SPEC = {
    "case_id": "case3", "config_name": "case3_v13.json",
    "out_dir": "P3_case3_singlejob_v21disc4l0_r4_mediumq64_entryq",
    "bundle_name": "AUTODRV_C3_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R4_MQ64.pbs",
    "manifest_name": "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R4_MQ64_MANIFEST.json",
    "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R4_MQ64",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v21disc4l0_mediumq64_entryq",
    "contract_id": "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R4_MQ64",
    "batch_name": "M1_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R4_MQ64",
    "campaign_id": "AUTODRV_V1_CASE3_V21DISC4L0_R4_MQ64",
    "operation_id": "AUTODRV_V1_CASE3_SINGLEJOB_RUN_V21DISC4L0_R4_MQ64",
    "purpose": ("C3 V21DISC4L0_R4 Muse-directed continuation after R3 1431259 STOPPED_MAX_CYCLES at accepted cycle30 (c30 RF2 1.6048034kN=39.5937% peak, hold -0.1071%, healing0/0, not severed); resume accepted cycle30, extend max_cycles 30->80, mediumq 64GB/36h, same multi-hotspot/disc4l0/donor/R=4*l0/gates/healing/hold/snap criteria; continue to RF2<=5% peak severance."),
    "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
}

def prepare_config():
    base=json.loads((CFG_DIR/"case3_v12.json").read_text(encoding="utf-8"))
    cfg=copy.deepcopy(base)
    cfg["title"]="C3 V21DISC4L0_R4 checkpoint-resume cycle30 max_cycles80"
    cfg["cycle"]["max_cycles"]=80
    rb=cfg["cycle"].setdefault("rollback",{})
    rb["resume_from_accepted_cycle"]=30
    rb["allow_config_change_on_resume"]=True
    rb["allow_config_change_on_snap_resume"]=True
    old=(cfg.get("upgrade_note") or "").strip()
    cfg["upgrade_note"]=(old+" | " if old else "")+("V21DISC4L0_R4 Muse-directed: R3 1431259 STOPPED_MAX_CYCLES at accepted cycle30 (1.6048034kN=39.5937% peak; not severed); resume accepted cycle30, max_cycles 30->80; same donor/multi-hotspot 4*l0 disc/R=4*l0/gates/healing/hold/snap criteria unchanged; mediumq 64GB/36h.")
    cfg["v13_change_note"]="23 Dec 2026: R4 resume accepted cycle30, max_cycles 30->80; gates/advance/multi-hotspot/donor unchanged."
    out=CFG_DIR/SPEC["config_name"]
    out.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n")
    return out

def main():
    cp=prepare_config(); csha=sha256_file(cp); built=stageb.build_one(SPEC)
    donor="models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P3_case3_disc4l0_donor_v21/PK_C3_DISC4L0_D0.inp"
    built.update({"config_name":SPEC["config_name"],"config_sha256":csha.upper(),"donor_deck":donor,"donor_sha256":sha256_file(REPO/donor).upper(),
                  "packaged_manifest_path":"models/pandey_kumar_mode1/336_autonomous_driver_v1/"+SPEC["out_dir"]+"/"+SPEC["manifest_name"]})
    out=HERE/"C3_V21DISC4L0_R4_PACKAGE_BUILD_20261223.json"
    out.write_text(json.dumps(built,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps(built,indent=2,sort_keys=True))

if __name__=="__main__":
    main()
