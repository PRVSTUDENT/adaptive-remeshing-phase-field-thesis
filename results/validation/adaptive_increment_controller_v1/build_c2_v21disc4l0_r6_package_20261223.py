#!/usr/bin/env python3
"""Build C2 V21DISC4L0 R6: Muse-directed cycle16 checkpoint-resume gradual multi-hotspot + line search."""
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
    "case_id": "case2", "config_name": "case2_v15.json",
    "out_dir": "P1_case2_singlejob_v21disc4l0_r6_entryq",
    "bundle_name": "AUTODRV_C2_BUNDLE.tar.gz",
    "pbs_name": "submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R6.pbs",
    "manifest_name": "M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R6_MANIFEST.json",
    "job_name": "PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R6",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_r1_entryq",
    "contract_id": "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R6",
    "batch_name": "M1_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R6",
    "campaign_id": "AUTODRV_V1_CASE2_V21DISC4L0_R6",
    "operation_id": "AUTODRV_V1_CASE2_SINGLEJOB_RUN_V21DISC4L0_R6",
    "purpose": "C2 V21DISC4L0_R6 Muse-directed checkpoint-resume from accepted cycle16 with gradual multi-hotspot refinement + sliver repair + line search (mediumq 64GB/36h). R4/R5 cycle19 Step1 inc1 failed with 211->26 distorted slivers; resume cycle16 (819 d>=0.30 nodes, 2 hotspots, right cluster coarse 55 elems >0.5l0). Gradual rings: 4*l0 disc + 0.5*l0 guard core h<=0.5l0, ring1 +1*l0 target <=1.0l0, ring2 +2*l0 target <=2.0l0; relaxed constrained smoothing repair; step1/step2 line_search=true; same disc4l0 donor/R=4*l0/gates/early intervention/cosine settle 0.49/documented snap. Local cycle16 test: h guard PASS, h_max 0.003746 mm <=0.00375, 11739 elems, 1 elem <10deg (min angle 7.9deg), hotspot guards PASS. old 1431298 consumed, same run_dir.",
    "walltime": "36:00:00", "walltime_hours": 36, "memory_gb": 64,
}

def prepare_config():
    base = json.loads((CFG_DIR / "case2_v14.json").read_text(encoding="utf-8"))
    cfg = copy.deepcopy(base)
    cfg["title"] = "C2 V21DISC4L0_R6 cycle16 resume gradual multi-hotspot + sliver repair + line search"
    cfg["cycle"]["step1_line_search"] = True
    cfg["cycle"]["step2_line_search"] = True
    mh = cfg["cycle"]["refinement"]["multi_hotspot"]
    mh["gradual_ring_count"] = 2
    mh["gradual_ring_width_l0_mult"] = 1.0
    mh["guard_margin_l0_mult"] = 0.5
    mh["notes"] = ("Muse-directed C2 cycle16 resume: 4*l0 disc + 0.5*l0 guard core h<=0.5l0, "
                   "two gradual outer rings each 1*l0 wide with targets <=1.0l0 and <=2.0l0; "
                   "per-hotspot path-ahead guards; h<=l0/2 gate unchanged; no future path seeded.")
    rb = cfg["cycle"].setdefault("rollback", {})
    rb["resume_from_accepted_cycle"] = 16
    old = (cfg.get("upgrade_note") or "").strip()
    cfg["upgrade_note"] = (old + " | " if old else "") + (
        "V21DISC4L0_R6 Muse-directed: C2 R4/R5 cycle19 solver failures after multi-hotspot refinement; "
        "resume accepted cycle16 with gradual multi-hotspot rings (core <=0.5l0, +1*l0 ring <=1.0l0, +2*l0 ring <=2.0l0), "
        "relaxed sliver repair, step1/step2 line_search=true; same donor/disc/gates/early intervention/documented snap; "
        "local h guard PASS, elems 11739, 1 elem <10deg min angle 7.9deg."
    )
    cfg["v15_change_note"] = ("23 Dec 2026 Muse-directed: cycle16 checkpoint-resume, gradual hotspot refinement rings, line search; same gates/donor/R.")
    out = CFG_DIR / SPEC["config_name"]
    out.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    return out

def main():
    cp = prepare_config(); csha = sha256_file(cp); built = stageb.build_one(SPEC)
    donor = "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_disc4l0_donor_v21/PK_C2_DISC4L0_D0.inp"
    built.update({"config_name": SPEC["config_name"], "config_sha256": csha.upper(),
                  "donor_deck": donor, "donor_sha256": sha256_file(REPO / donor).upper(),
                  "packaged_manifest_path": "models/pandey_kumar_mode1/336_autonomous_driver_v1/" + SPEC["out_dir"] + "/" + SPEC["manifest_name"]})
    out = HERE / "C2_V21DISC4L0_R6_PACKAGE_BUILD_20261223.json"
    out.write_text(json.dumps(built, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(built, indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
