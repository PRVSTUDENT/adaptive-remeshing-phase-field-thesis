#!/usr/bin/env python3
"""Build C2 V21DISC4L0 R7: cycle16 checkpoint-resume gradual multi-hotspot, line search disabled (R6 root-cause fix)."""
import copy, hashlib, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb
CFG_DIR = HERE / "autonomous_driver_configs"

def sha256_file(p):
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()

SPEC = {
    "case_id": "case2", "config_name": "case2_v16.json",
    "out_dir": "P1_case2_singlejob_v21disc4l0_r7_entryq",
    "bundle_name": "AUTODRV_C2_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R7.pbs",
    "manifest_name": "M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R7_MANIFEST.json",
    "job_name": "PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R7",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_r1_entryq",
    "contract_id": "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R7",
    "batch_name": "M1_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R7",
    "campaign_id": "AUTODRV_V1_CASE2_V21DISC4L0_R7",
    "operation_id": "AUTODRV_V1_CASE2_SINGLEJOB_RUN_V21DISC4L0_R7",
    "purpose": ("C2 V21DISC4L0_R7 root-cause fix for R6 cycle17 Step-1 solver failure: R6 cycle17 iterations 1-10 converged normally, then line-search trial at iteration11 blew residual 3.3e-4 -> 577 at node5873 DOF3 (d=0.9768) and stuck at alpha=1e-4; original accepted cycle17 had line-search disabled. Resume accepted cycle16 with same gradual multi-hotspot rings (4*l0 disc, 0.5*l0 guard core <=0.5l0, rings <=1.0/2.0l0), same sliver repair, same donor/disc/gates/early intervention/cosine settle, but step1/step2_line_search=false. mediumq 64GB/36h. old 1431312 consumed, same run_dir."),
    "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
}

def prepare_config():
    base = json.loads((CFG_DIR / "case2_v15.json").read_text(encoding="utf-8"))
    cfg = copy.deepcopy(base)
    cfg["title"] = "C2 V21DISC4L0_R7 cycle16 resume gradual multi-hotspot, line search disabled (R6 root-cause fix)"
    cfg["cycle"]["step1_line_search"] = False
    cfg["cycle"]["step2_line_search"] = False
    rb = cfg["cycle"].setdefault("rollback", {})
    rb["resume_from_accepted_cycle"] = 16
    old = (cfg.get("upgrade_note") or "").strip()
    cfg["upgrade_note"] = (old + " | " if old else "") + (
        "V21DISC4L0_R7 root-cause fix: R6 1431312 cycle17 Step-1 converged iterations 1-10 then Abaqus line-search at iteration11 produced residual explosion 3.3e-4 -> 577 at node5873 DOF3 (d=0.9768), stuck at alpha=1e-4, H2/H3 cutbacks failed; original accepted cycle17 used line-search=0. Same cycle16 resume, gradual multi-hotspot rings, sliver repair, donor/R/targets/gates unchanged; step1/step2_line_search=false."
    )
    cfg["v16_change_note"] = ("23 Dec 2026: R7 root-cause fix; disable Abaqus line search on UEL trials; same cycle16 donor/resume, gradual multi-hotspot rings, halo 0.5*l0, gates/disc radius unchanged.")
    out = CFG_DIR / SPEC["config_name"]
    out.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    return out

def main():
    cp = prepare_config(); csha = sha256_file(cp); built = stageb.build_one(SPEC)
    donor = "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_disc4l0_donor_v21/PK_C2_DISC4L0_D0.inp"
    built.update({"config_name": SPEC["config_name"], "config_sha256": csha.upper(),
                  "donor_deck": donor, "donor_sha256": sha256_file(REPO / donor).upper(),
                  "packaged_manifest_path": "models/pandey_kumar_mode1/336_autonomous_driver_v1/" + SPEC["out_dir"] + "/" + SPEC["manifest_name"]})
    out = HERE / "C2_V21DISC4L0_R7_PACKAGE_BUILD_20261223.json"
    out.write_text(json.dumps(built, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(built, indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
