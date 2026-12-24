#!/usr/bin/env python3
"""Build C1, C2 R14, and C4 R5 near-zero RF tail checkpoint-resume packages."""
from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
import build_autodrv_stageb_packages as stageb  # noqa: E402

CFG_DIR = HERE / "autonomous_driver_configs"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def _prepare_c1() -> Path:
    cfg = copy.deepcopy(json.loads((CFG_DIR / "case1_v16.json").read_text(encoding="utf-8")))
    cfg["title"] = "C1 V21DISC4L0_TAIL checkpoint-resume cycle21 to near-zero RF2<=0.05% peak"
    cfg["cycle"]["max_cycles"] = 40
    cfg["cycle"]["rollback"] = {
        "policy": "half_advance",
        "restart_last_accepted_on_resume": False,
        "allow_config_change_on_resume": True,
        "resume_from_accepted_cycle": 21,
    }
    cfg["cycle"]["rf_tail_extension"] = {
        "enabled": True,
        "target_rf2_fraction_of_peak": 0.0005,
        "u2_advance_mm": 0.0001,
        "step2_num_increments": 100,
        "step2_settle_frac": 0.45,
        "notes": "Extend C1 beyond canonical 5% severance (c21 RF2=0.514% peak, u2=0.00645mm) to RF2<=0.05% peak (0.000377 kN); canonical severance.rf2_fraction_of_peak=0.05 unchanged.",
    }
    cfg["v17_tail_note"] = "24 Dec 2026: Agent2 checkpoint-resume C1 c21 near-zero RF tail extension (target<=0.05% peak)."
    out = CFG_DIR / "case1_v17.json"
    out.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    return out


def _prepare_c2() -> Path:
    cfg = copy.deepcopy(json.loads((CFG_DIR / "case2_v23.json").read_text(encoding="utf-8")))
    cfg["title"] = "C2 V21DISC4L0_R14_TAIL checkpoint-resume cycle23 to near-zero RF2<=0.01% peak"
    cfg["cycle"]["max_cycles"] = 35
    rb = cfg["cycle"].setdefault("rollback", {})
    rb["restart_last_accepted_on_resume"] = False
    rb["allow_config_change_on_resume"] = True
    rb["allow_config_change_on_snap_resume"] = True
    rb["resume_from_accepted_cycle"] = 23
    cfg["cycle"]["rf_tail_extension"] = {
        "enabled": True,
        "target_rf2_fraction_of_peak": 0.0001,
        "u2_advance_mm": 0.00015,
        "step2_num_increments": 100,
        "step2_settle_frac": 0.49,
        "notes": "Extend C2 R14 beyond canonical 5% severance (c23 RF2=0.0843% peak, u2=0.007865mm) in clean dedicated run_dir to RF2<=0.01% peak (0.000054 kN); preserves R14 and R15 untouched.",
    }
    cfg["v25_tail_note"] = "24 Dec 2026: Agent2 checkpoint-resume C2 R14 c23 near-zero RF tail extension (target<=0.01% peak)."
    out = CFG_DIR / "case2_v25.json"
    out.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    return out


def _prepare_c4() -> Path:
    cfg = copy.deepcopy(json.loads((CFG_DIR / "case4_v19.json").read_text(encoding="utf-8")))
    cfg["title"] = "C4 V21DISC4L0_R5_TAIL checkpoint-resume cycle31 to near-zero RF2<=0.05% peak"
    cfg["cycle"]["max_cycles"] = 55
    rb = cfg["cycle"].setdefault("rollback", {})
    rb["restart_last_accepted_on_resume"] = False
    rb["allow_config_change_on_resume"] = True
    rb["allow_config_change_on_snap_resume"] = True
    rb["resume_from_accepted_cycle"] = 31
    cfg["cycle"]["rf_tail_extension"] = {
        "enabled": True,
        "target_rf2_fraction_of_peak": 0.0005,
        "u2_advance_mm": 5e-05,
        "step2_num_increments": 100,
        "step2_settle_frac": 0.49,
        "notes": "Extend C4 R4 beyond canonical 5% severance (c31 RF2=3.7069% peak, u2=0.007070mm) to RF2<=0.05% peak (0.000362 kN); canonical severance.rf2_fraction_of_peak=0.05 unchanged.",
    }
    cfg["v20_tail_note"] = "24 Dec 2026: Agent2 checkpoint-resume C4 R4 c31 near-zero RF tail extension (target<=0.05% peak)."
    out = CFG_DIR / "case4_v20.json"
    out.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    return out


SPECS = [
    (
        _prepare_c1,
        "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_disc4l0_donor_v21/PK_C1_DISC4L0_D0.inp",
        {
            "case_id": "case1",
            "config_name": "case1_v17.json",
            "out_dir": "P0_case1_singlejob_v21disc4l0_tail_entryq",
            "bundle_name": "AUTODRV_C1_BUNDLE.tar.gz",
            "pbs_name": "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_TAIL.pbs",
            "manifest_name": "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_TAIL_MANIFEST.json",
            "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_TAIL",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v21disc4l0_entryq",
            "contract_id": "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21DISC4L0_TAIL",
            "batch_name": "M1_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_TAIL",
            "campaign_id": "AUTODRV_V1_CASE1_V21DISC4L0_TAIL",
            "operation_id": "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V21DISC4L0_TAIL",
            "purpose": "C1 V21DISC4L0_TAIL checkpoint-resume from accepted cycle21 (RF2=0.514% peak, u2=0.00645mm) to extend RF tail near-zero (target RF2<=0.05% peak = 0.000377 kN); canonical 5% severance gate unchanged; shortq 16GB/12h.",
            "walltime": "12:00:00",
            "walltime_hours": 12,
            "memory_gb": 16,
        },
        "C1_V21DISC4L0_TAIL_PACKAGE_BUILD_20261224.json",
    ),
    (
        _prepare_c2,
        "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_disc4l0_donor_v21/PK_C2_DISC4L0_D0.inp",
        {
            "case_id": "case2",
            "config_name": "case2_v25.json",
            "out_dir": "P1_case2_singlejob_v21disc4l0_r14_tail_entryq",
            "bundle_name": "AUTODRV_C2_BUNDLE.tar.gz",
            "pbs_name": "submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R14_TAIL.pbs",
            "manifest_name": "M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R14_TAIL_MANIFEST.json",
            "job_name": "PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R14_TAIL",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_r14_tail_entryq",
            "contract_id": "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R14_TAIL",
            "batch_name": "M1_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R14_TAIL",
            "campaign_id": "AUTODRV_V1_CASE2_V21DISC4L0_R14_TAIL",
            "operation_id": "AUTODRV_V1_CASE2_SINGLEJOB_RUN_V21DISC4L0_R14_TAIL",
            "purpose": "C2 V21DISC4L0_R14_TAIL checkpoint-resume from R14 accepted cycle23 (RF2=0.0843% peak, u2=0.007865mm) in clean dedicated run_dir to extend RF tail near-zero (target RF2<=0.01% peak = 0.000054 kN); preserves R14 and R15 untouched; canonical 5% severance gate unchanged; mediumq 64GB/36h.",
            "walltime": "36:00:00",
            "walltime_hours": 36,
            "memory_gb": 64,
        },
        "C2_V21DISC4L0_R14_TAIL_PACKAGE_BUILD_20261224.json",
    ),
    (
        _prepare_c4,
        "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_disc4l0_donor_v21/PK_C4_DISC4L0_D0.inp",
        {
            "case_id": "case4",
            "config_name": "case4_v20.json",
            "out_dir": "P2_case4_singlejob_v21disc4l0_r5_tail_annuli_entryq",
            "bundle_name": "AUTODRV_C4_BUNDLE.tar.gz",
            "pbs_name": "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R5_TAIL.pbs",
            "manifest_name": "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R5_TAIL_MANIFEST.json",
            "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R5_TAIL",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21disc4l0_annuli_entryq",
            "contract_id": "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R5_TAIL",
            "batch_name": "M1_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R5_TAIL",
            "campaign_id": "AUTODRV_V1_CASE4_V21DISC4L0_R5_TAIL",
            "operation_id": "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V21DISC4L0_R5_TAIL",
            "purpose": "C4 V21DISC4L0_R5_TAIL checkpoint-resume from R4 accepted cycle31 (RF2=3.7069% peak, u2=0.007070mm) to extend RF tail near-zero (target RF2<=0.05% peak = 0.000362 kN); canonical 5% severance gate unchanged; mediumq 64GB/36h.",
            "walltime": "36:00:00",
            "walltime_hours": 36,
            "memory_gb": 64,
        },
        "C4_V21DISC4L0_R5_TAIL_PACKAGE_BUILD_20261224.json",
    ),
]


def main() -> None:
    results = {}
    for prep_fn, donor_rel, spec, out_json in SPECS:
        cfg_path = prep_fn()
        csha = sha256_file(cfg_path)
        built = stageb.build_one(spec)
        built.update({
            "config_name": spec["config_name"],
            "config_sha256": csha,
            "donor_deck": donor_rel,
            "donor_sha256": sha256_file(REPO / donor_rel),
            "packaged_manifest_path": "models/pandey_kumar_mode1/336_autonomous_driver_v1/" + spec["out_dir"] + "/" + spec["manifest_name"],
            "contract_id": spec["contract_id"],
            "campaign_id": spec["campaign_id"],
            "operation_id": spec["operation_id"],
            "job_name": spec["job_name"],
            "run_dir": spec["run_dir"],
            "pbs_name": spec["pbs_name"],
            "bundle_name": spec["bundle_name"],
            "manifest_name": spec["manifest_name"],
            "walltime_hours": spec["walltime_hours"],
            "memory_gb": spec["memory_gb"],
        })
        out_path = HERE / out_json
        out_path.write_text(json.dumps(built, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        results[spec["case_id"]] = built
    print(json.dumps(results, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
